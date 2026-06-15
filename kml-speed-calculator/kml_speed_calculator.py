#!/usr/bin/env python3
"""
KML Average Speed Calculator

Parses KML files with GPS coordinates and timestamps to calculate average speeds.
Generates a PDF report with per-segment and 30-second interval speed analysis.

Supports:
  - gx:Track elements (Google Earth extended format)
  - Placemark elements with TimeStamp/Point
"""

import argparse
import math
import os
import sys
import xml.etree.ElementTree as ET
from datetime import datetime, timedelta, timezone
from typing import List, Optional, Tuple

from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import cm
from reportlab.platypus import (
    HRFlowable,
    Paragraph,
    SimpleDocTemplate,
    Spacer,
    Table,
    TableStyle,
)

# ─── KML namespace constants ──────────────────────────────────────────────────

KML_NS = "http://www.opengis.net/kml/2.2"
GX_NS = "http://www.google.com/kml/ext/2.2"

# ─── Geodesy ─────────────────────────────────────────────────────────────────


def haversine_distance(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    """Return the great-circle distance in metres between two WGS-84 points."""
    R = 6_371_000  # Earth mean radius in metres

    phi1, phi2 = math.radians(lat1), math.radians(lat2)
    d_phi = math.radians(lat2 - lat1)
    d_lam = math.radians(lon2 - lon1)

    a = math.sin(d_phi / 2) ** 2 + math.cos(phi1) * math.cos(phi2) * math.sin(d_lam / 2) ** 2
    return R * 2 * math.atan2(math.sqrt(a), math.sqrt(1 - a))


# ─── Timestamp helpers ────────────────────────────────────────────────────────

_TS_FORMATS = (
    "%Y-%m-%dT%H:%M:%SZ",
    "%Y-%m-%dT%H:%M:%S.%fZ",
    "%Y-%m-%dT%H:%M:%S",
    "%Y-%m-%dT%H:%M:%S.%f",
    "%Y-%m-%d %H:%M:%S",
)


def parse_timestamp(text: str) -> Optional[datetime]:
    """Parse an ISO-8601 timestamp string; returns a naive UTC datetime or None."""
    text = text.strip()

    # Try strptime for known formats first (handles Z suffix)
    for fmt in _TS_FORMATS:
        try:
            return datetime.strptime(text, fmt)
        except ValueError:
            pass

    # Handle explicit numeric timezone offset (+HH:MM or -HH:MM)
    try:
        dt = datetime.fromisoformat(text)
        if dt.tzinfo is not None:
            dt = dt.astimezone(timezone.utc).replace(tzinfo=None)
        return dt
    except ValueError:
        pass

    return None


def to_naive_utc(dt: datetime) -> datetime:
    """Convert a datetime to a naive UTC datetime."""
    if dt.tzinfo is not None:
        return dt.astimezone(timezone.utc).replace(tzinfo=None)
    return dt


# ─── KML parsing ─────────────────────────────────────────────────────────────

Point = Tuple[datetime, float, float, float]  # (timestamp, lat, lon, alt_m)


def _parse_gx_tracks(root: ET.Element) -> List[Point]:
    """Extract points from gx:Track elements."""
    points: List[Point] = []
    for track in root.iter(f"{{{GX_NS}}}Track"):
        whens = list(track.iter(f"{{{KML_NS}}}when"))
        coords = list(track.iter(f"{{{GX_NS}}}coord"))

        if len(whens) != len(coords):
            print(
                f"Warning: gx:Track has {len(whens)} <when> elements but "
                f"{len(coords)} <gx:coord> elements — skipping track."
            )
            continue

        for when_el, coord_el in zip(whens, coords):
            if when_el.text is None or coord_el.text is None:
                continue
            ts = parse_timestamp(when_el.text)
            if ts is None:
                continue
            parts = coord_el.text.strip().split()
            if len(parts) < 2:
                continue
            # gx:coord order: lon lat [alt]
            lon, lat = float(parts[0]), float(parts[1])
            alt = float(parts[2]) if len(parts) > 2 else 0.0
            points.append((ts, lat, lon, alt))

    return points


def _parse_placemark_timestamps(root: ET.Element) -> List[Point]:
    """Extract points from Placemark + TimeStamp + Point elements."""
    points: List[Point] = []
    for pm in root.iter(f"{{{KML_NS}}}Placemark"):
        when_el = pm.find(f".//{{{KML_NS}}}TimeStamp/{{{KML_NS}}}when")
        if when_el is None or not when_el.text:
            continue
        ts = parse_timestamp(when_el.text)
        if ts is None:
            continue

        coord_el = pm.find(f".//{{{KML_NS}}}Point/{{{KML_NS}}}coordinates")
        if coord_el is None or not coord_el.text:
            continue
        # KML coordinates order: lon,lat[,alt]
        parts = coord_el.text.strip().split(",")
        if len(parts) < 2:
            continue
        lon, lat = float(parts[0]), float(parts[1])
        alt = float(parts[2]) if len(parts) > 2 else 0.0
        points.append((ts, lat, lon, alt))

    return sorted(points, key=lambda p: p[0])


def parse_kml(filepath: str) -> List[Point]:
    """
    Parse a KML file and return timestamped coordinate points.

    Tries gx:Track format first; falls back to Placemark/TimeStamp format.
    Returns a list sorted chronologically.
    """
    try:
        tree = ET.parse(filepath)
    except ET.ParseError as exc:
        sys.exit(f"Error: cannot parse KML file — {exc}")
    except FileNotFoundError:
        sys.exit(f"Error: file not found — {filepath}")

    root = tree.getroot()

    points = _parse_gx_tracks(root)
    if not points:
        points = _parse_placemark_timestamps(root)

    if not points:
        sys.exit("Error: no timestamped coordinates found in the KML file.")

    # Normalise to naive UTC and sort
    points = [(to_naive_utc(ts), lat, lon, alt) for ts, lat, lon, alt in points]
    points.sort(key=lambda p: p[0])
    return points


# ─── Speed calculations ───────────────────────────────────────────────────────


def calculate_segment_speeds(points: List[Point]) -> List[dict]:
    """
    Return per-segment speed data between every consecutive pair of points.

    Each entry contains:
        start_time, end_time, start_lat, start_lon, end_lat, end_lon,
        distance_m, duration_s, speed_kmh
    """
    segments = []
    for i in range(len(points) - 1):
        t1, lat1, lon1, _ = points[i]
        t2, lat2, lon2, _ = points[i + 1]

        duration_s = (t2 - t1).total_seconds()
        if duration_s <= 0:
            continue  # skip duplicate or reversed timestamps

        distance_m = haversine_distance(lat1, lon1, lat2, lon2)
        speed_kmh = (distance_m / duration_s) * 3.6

        segments.append(
            {
                "start_time": t1,
                "end_time": t2,
                "start_lat": lat1,
                "start_lon": lon1,
                "end_lat": lat2,
                "end_lon": lon2,
                "distance_m": distance_m,
                "duration_s": duration_s,
                "speed_kmh": speed_kmh,
            }
        )
    return segments


def calculate_interval_speeds(
    points: List[Point],
    interval_seconds: int = 30,
) -> List[dict]:
    """
    Aggregate points into fixed-duration windows and compute average speed.

    Windows are anchored at the timestamp of the first point and tiled forward
    until the last point is covered.

    Each entry contains:
        interval_start, interval_end, point_count,
        total_distance_m, actual_duration_s, avg_speed_kmh
    """
    if len(points) < 2:
        return []

    origin = points[0][0]
    end_ts = points[-1][0]
    delta = timedelta(seconds=interval_seconds)

    intervals: List[dict] = []
    window_start = origin

    while window_start < end_ts:
        window_end = window_start + delta

        # Collect all points whose timestamp falls within [window_start, window_end)
        # Include the right boundary only for the final window
        in_window = [p for p in points if window_start <= p[0] < window_end]

        # Also include the first point of the next window as the "closing" point
        # so we can measure distance right up to window_end
        closing = next((p for p in points if p[0] >= window_end), None)
        measure_points = in_window + ([closing] if closing else [])

        if len(measure_points) >= 2:
            total_distance = sum(
                haversine_distance(
                    measure_points[j][1], measure_points[j][2],
                    measure_points[j + 1][1], measure_points[j + 1][2],
                )
                for j in range(len(measure_points) - 1)
            )
            actual_duration = (measure_points[-1][0] - measure_points[0][0]).total_seconds()
            avg_speed_kmh = (total_distance / actual_duration * 3.6) if actual_duration > 0 else 0.0
        else:
            total_distance = 0.0
            actual_duration = 0.0
            avg_speed_kmh = 0.0

        intervals.append(
            {
                "interval_start": window_start,
                "interval_end": min(window_end, end_ts),
                "point_count": len(in_window),
                "total_distance_m": total_distance,
                "actual_duration_s": actual_duration,
                "avg_speed_kmh": avg_speed_kmh,
            }
        )
        window_start = window_end

    return intervals


# ─── PDF report ───────────────────────────────────────────────────────────────

_DARK = colors.HexColor("#1a1a2e")
_STRIPE = colors.HexColor("#f0f4f8")

_HEADER_STYLE = TableStyle(
    [
        ("BACKGROUND", (0, 0), (-1, 0), _DARK),
        ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
        ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
        ("FONTSIZE", (0, 0), (-1, 0), 8),
        ("FONTNAME", (0, 1), (-1, -1), "Helvetica"),
        ("FONTSIZE", (0, 1), (-1, -1), 8),
        ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, _STRIPE]),
        ("ALIGN", (0, 0), (-1, -1), "CENTER"),
        ("GRID", (0, 0), (-1, -1), 0.25, colors.grey),
        ("PADDING", (0, 0), (-1, -1), 3),
        ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
    ]
)


def _fmt_duration(seconds: float) -> str:
    s = int(seconds)
    h, rem = divmod(s, 3600)
    m, sec = divmod(rem, 60)
    return f"{h:02d}h {m:02d}m {sec:02d}s"


def generate_pdf_report(
    kml_filename: str,
    points: List[Point],
    segments: List[dict],
    intervals: List[dict],
    output_path: str,
    interval_seconds: int = 30,
) -> None:
    """Render a PDF forensic speed report to *output_path*."""
    doc = SimpleDocTemplate(
        output_path,
        pagesize=A4,
        rightMargin=1.5 * cm,
        leftMargin=1.5 * cm,
        topMargin=2 * cm,
        bottomMargin=2 * cm,
    )

    styles = getSampleStyleSheet()
    title_style = ParagraphStyle(
        "ReportTitle", parent=styles["Title"], fontSize=18, spaceAfter=4
    )
    heading_style = ParagraphStyle(
        "SectionHeading",
        parent=styles["Heading2"],
        fontSize=12,
        spaceBefore=14,
        spaceAfter=4,
    )
    normal = styles["Normal"]
    small = ParagraphStyle("Small", parent=normal, fontSize=7.5, textColor=colors.grey)

    story = []

    # ── Title block ────────────────────────────────────────────────────────────
    story.append(Paragraph("KML Speed Analysis Report", title_style))
    story.append(
        Paragraph(
            f"Digital Forensic Speed Report &mdash; "
            f"Generated: {datetime.utcnow().strftime('%Y-%m-%d %H:%M:%S')} UTC",
            normal,
        )
    )
    story.append(HRFlowable(width="100%", thickness=1, color=colors.grey))
    story.append(Spacer(1, 0.3 * cm))

    # ── Summary block ──────────────────────────────────────────────────────────
    story.append(Paragraph("File &amp; Journey Summary", heading_style))

    if points and segments:
        start_ts, end_ts = points[0][0], points[-1][0]
        total_duration = (end_ts - start_ts).total_seconds()
        total_distance = sum(s["distance_m"] for s in segments)
        overall_avg = (total_distance / total_duration * 3.6) if total_duration > 0 else 0.0
        max_speed = max(s["speed_kmh"] for s in segments)
        min_speed = min(s["speed_kmh"] for s in segments)

        info_rows = [
            ["Source File", kml_filename],
            ["Total GPS Points", str(len(points))],
            ["Start Time (UTC)", start_ts.strftime("%Y-%m-%d %H:%M:%S")],
            ["End Time (UTC)", end_ts.strftime("%Y-%m-%d %H:%M:%S")],
            ["Total Duration", _fmt_duration(total_duration)],
            ["Total Distance", f"{total_distance / 1000:.3f} km  ({total_distance:.1f} m)"],
            ["Overall Average Speed", f"{overall_avg:.2f} km/h"],
            ["Maximum Segment Speed", f"{max_speed:.2f} km/h"],
            ["Minimum Segment Speed", f"{min_speed:.2f} km/h"],
            ["Interval Size", f"{interval_seconds} seconds"],
        ]

        tbl = Table(info_rows, colWidths=[5.5 * cm, 12 * cm])
        tbl.setStyle(
            TableStyle(
                [
                    ("FONTNAME", (0, 0), (0, -1), "Helvetica-Bold"),
                    ("FONTNAME", (1, 0), (1, -1), "Helvetica"),
                    ("FONTSIZE", (0, 0), (-1, -1), 9),
                    ("ROWBACKGROUNDS", (0, 0), (-1, -1), [colors.white, _STRIPE]),
                    ("GRID", (0, 0), (-1, -1), 0.25, colors.grey),
                    ("PADDING", (0, 0), (-1, -1), 4),
                ]
            )
        )
        story.append(tbl)

    # ── 30-second interval table ───────────────────────────────────────────────
    story.append(
        Paragraph(f"{interval_seconds}-Second Interval Speed Analysis", heading_style)
    )
    story.append(
        Paragraph(
            "Average speed for each consecutive fixed-duration window. "
            "Distance is measured via the Haversine formula on WGS-84.",
            normal,
        )
    )
    story.append(Spacer(1, 0.2 * cm))

    iv_data = [["#", "Window Start", "Window End", "Duration (s)", "Distance (m)", "Avg Speed (km/h)", "Points"]]
    for idx, iv in enumerate(intervals, start=1):
        iv_data.append(
            [
                str(idx),
                iv["interval_start"].strftime("%H:%M:%S"),
                iv["interval_end"].strftime("%H:%M:%S"),
                f"{iv['actual_duration_s']:.1f}",
                f"{iv['total_distance_m']:.1f}",
                f"{iv['avg_speed_kmh']:.2f}",
                str(iv["point_count"]),
            ]
        )

    iv_table = Table(
        iv_data,
        colWidths=[1 * cm, 3 * cm, 3 * cm, 2.6 * cm, 2.8 * cm, 3.5 * cm, 1.6 * cm],
        repeatRows=1,
    )
    iv_table.setStyle(_HEADER_STYLE)
    story.append(iv_table)

    # ── Segment-by-segment table ───────────────────────────────────────────────
    story.append(Paragraph("Segment-by-Segment Speed Detail", heading_style))
    story.append(
        Paragraph(
            "Speed between each consecutive GPS coordinate pair.",
            normal,
        )
    )
    story.append(Spacer(1, 0.2 * cm))

    seg_data = [["#", "Start Time", "End Time", "Duration (s)", "Distance (m)", "Speed (km/h)"]]
    for idx, seg in enumerate(segments, start=1):
        seg_data.append(
            [
                str(idx),
                seg["start_time"].strftime("%H:%M:%S"),
                seg["end_time"].strftime("%H:%M:%S"),
                f"{seg['duration_s']:.1f}",
                f"{seg['distance_m']:.1f}",
                f"{seg['speed_kmh']:.2f}",
            ]
        )

    seg_table = Table(
        seg_data,
        colWidths=[1 * cm, 3.5 * cm, 3.5 * cm, 3 * cm, 3 * cm, 3.5 * cm],
        repeatRows=1,
    )
    seg_table.setStyle(_HEADER_STYLE)
    story.append(seg_table)

    # ── Footer ─────────────────────────────────────────────────────────────────
    story.append(Spacer(1, 0.5 * cm))
    story.append(HRFlowable(width="100%", thickness=0.5, color=colors.grey))
    story.append(Spacer(1, 0.15 * cm))
    story.append(
        Paragraph(
            "Generated by KML Average Speed Calculator &mdash; "
            "For Digital Forensic and Law Enforcement Use Only",
            small,
        )
    )

    doc.build(story)


# ─── CLI entry point ──────────────────────────────────────────────────────────


def main() -> None:
    parser = argparse.ArgumentParser(
        description=(
            "Parse a KML file with GPS coordinates and timestamps, "
            "calculate average speeds, and produce a PDF forensic report."
        )
    )
    parser.add_argument("kml_file", help="Path to the input KML file")
    parser.add_argument("output_pdf", help="Path for the output PDF report")
    parser.add_argument(
        "--interval",
        type=int,
        default=30,
        metavar="SECONDS",
        help="Window size in seconds for interval speed aggregation (default: 30)",
    )
    args = parser.parse_args()

    print(f"Parsing KML file: {args.kml_file}")
    points = parse_kml(args.kml_file)
    print(f"  Found {len(points)} timestamped coordinate(s).")

    print("Calculating segment speeds…")
    segments = calculate_segment_speeds(points)
    print(f"  {len(segments)} segment(s) computed.")

    print(f"Calculating {args.interval}-second interval speeds…")
    intervals = calculate_interval_speeds(points, interval_seconds=args.interval)
    print(f"  {len(intervals)} interval(s) computed.")

    if segments:
        total_dist = sum(s["distance_m"] for s in segments)
        total_time = sum(s["duration_s"] for s in segments)
        overall_avg = (total_dist / total_time * 3.6) if total_time > 0 else 0.0
        speeds = [s["speed_kmh"] for s in segments]
        print("\nSummary:")
        print(f"  Total distance   : {total_dist / 1000:.3f} km")
        print(f"  Total duration   : {_fmt_duration(total_time)}")
        print(f"  Overall avg speed: {overall_avg:.2f} km/h")
        print(f"  Max segment speed: {max(speeds):.2f} km/h")
        print(f"  Min segment speed: {min(speeds):.2f} km/h")

    print(f"\nGenerating PDF report: {args.output_pdf}")
    generate_pdf_report(
        kml_filename=os.path.basename(args.kml_file),
        points=points,
        segments=segments,
        intervals=intervals,
        output_path=args.output_pdf,
        interval_seconds=args.interval,
    )
    print("Done.")


if __name__ == "__main__":
    main()
