"""Unit tests for kml_speed_calculator.py"""

import math
import os
import sys
import tempfile
import xml.etree.ElementTree as ET
from datetime import datetime, timedelta

import pytest

# Allow importing from parent directory
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from kml_speed_calculator import (
    calculate_interval_speeds,
    calculate_segment_speeds,
    haversine_distance,
    parse_kml,
    parse_timestamp,
)


# ─── haversine_distance ───────────────────────────────────────────────────────


class TestHaversineDistance:
    def test_same_point_returns_zero(self):
        assert haversine_distance(51.5, -0.1, 51.5, -0.1) == 0.0

    def test_known_distance_london_to_paris(self):
        # London (51.5074° N, 0.1278° W) → Paris (48.8566° N, 2.3522° E)
        # Expected ≈ 340 km
        dist = haversine_distance(51.5074, -0.1278, 48.8566, 2.3522)
        assert 335_000 < dist < 345_000, f"Expected ~340 km, got {dist/1000:.1f} km"

    def test_short_distance_is_positive(self):
        # Two points ~111 m apart (0.001° lat shift)
        dist = haversine_distance(51.5000, -0.1000, 51.5010, -0.1000)
        assert dist > 0

    def test_symmetry(self):
        d1 = haversine_distance(10.0, 20.0, 30.0, 40.0)
        d2 = haversine_distance(30.0, 40.0, 10.0, 20.0)
        assert math.isclose(d1, d2, rel_tol=1e-9)

    def test_equatorial_one_degree(self):
        # 1° of longitude at the equator ≈ 111.319 km
        dist = haversine_distance(0.0, 0.0, 0.0, 1.0)
        assert 111_000 < dist < 112_000, f"Unexpected: {dist}"


# ─── parse_timestamp ──────────────────────────────────────────────────────────


class TestParseTimestamp:
    def test_utc_zulu(self):
        dt = parse_timestamp("2024-01-15T10:30:00Z")
        assert dt == datetime(2024, 1, 15, 10, 30, 0)

    def test_fractional_seconds_zulu(self):
        dt = parse_timestamp("2024-01-15T10:30:00.500Z")
        assert dt is not None
        assert dt.second == 0
        assert dt.microsecond == 500_000

    def test_no_tz(self):
        dt = parse_timestamp("2024-01-15T10:30:00")
        assert dt == datetime(2024, 1, 15, 10, 30, 0)

    def test_space_separated(self):
        dt = parse_timestamp("2024-01-15 10:30:00")
        assert dt == datetime(2024, 1, 15, 10, 30, 0)

    def test_invalid_returns_none(self):
        assert parse_timestamp("not-a-date") is None
        assert parse_timestamp("") is None

    def test_strips_whitespace(self):
        dt = parse_timestamp("  2024-01-15T10:30:00Z  ")
        assert dt is not None


# ─── parse_kml ────────────────────────────────────────────────────────────────

GX_TRACK_KML = """<?xml version="1.0" encoding="UTF-8"?>
<kml xmlns="http://www.opengis.net/kml/2.2"
     xmlns:gx="http://www.google.com/kml/ext/2.2">
  <Document>
    <Placemark>
      <gx:Track>
        <when>2024-01-15T10:00:00Z</when>
        <when>2024-01-15T10:00:30Z</when>
        <when>2024-01-15T10:01:00Z</when>
        <gx:coord>-0.1276 51.5074 10.0</gx:coord>
        <gx:coord>-0.1280 51.5080 11.0</gx:coord>
        <gx:coord>-0.1284 51.5086 12.0</gx:coord>
      </gx:Track>
    </Placemark>
  </Document>
</kml>"""

PLACEMARK_KML = """<?xml version="1.0" encoding="UTF-8"?>
<kml xmlns="http://www.opengis.net/kml/2.2">
  <Document>
    <Placemark>
      <TimeStamp><when>2024-01-15T10:00:00Z</when></TimeStamp>
      <Point><coordinates>-0.1276,51.5074,10</coordinates></Point>
    </Placemark>
    <Placemark>
      <TimeStamp><when>2024-01-15T10:00:30Z</when></TimeStamp>
      <Point><coordinates>-0.1280,51.5080,11</coordinates></Point>
    </Placemark>
    <Placemark>
      <TimeStamp><when>2024-01-15T10:01:00Z</when></TimeStamp>
      <Point><coordinates>-0.1284,51.5086,12</coordinates></Point>
    </Placemark>
  </Document>
</kml>"""


def _write_tmp_kml(content: str) -> str:
    """Write KML content to a temporary file and return its path."""
    fd, path = tempfile.mkstemp(suffix=".kml")
    with os.fdopen(fd, "w") as f:
        f.write(content)
    return path


class TestParseKML:
    def test_gx_track_returns_three_points(self):
        path = _write_tmp_kml(GX_TRACK_KML)
        try:
            points = parse_kml(path)
        finally:
            os.unlink(path)
        assert len(points) == 3

    def test_gx_track_timestamps_are_sorted(self):
        path = _write_tmp_kml(GX_TRACK_KML)
        try:
            points = parse_kml(path)
        finally:
            os.unlink(path)
        timestamps = [p[0] for p in points]
        assert timestamps == sorted(timestamps)

    def test_gx_track_lat_lon_order(self):
        path = _write_tmp_kml(GX_TRACK_KML)
        try:
            points = parse_kml(path)
        finally:
            os.unlink(path)
        # First coord in KML: -0.1276 51.5074  → lon=-0.1276, lat=51.5074
        _, lat, lon, _ = points[0]
        assert math.isclose(lat, 51.5074, rel_tol=1e-4)
        assert math.isclose(lon, -0.1276, rel_tol=1e-4)

    def test_placemark_format_returns_three_points(self):
        path = _write_tmp_kml(PLACEMARK_KML)
        try:
            points = parse_kml(path)
        finally:
            os.unlink(path)
        assert len(points) == 3

    def test_placemark_lat_lon_order(self):
        path = _write_tmp_kml(PLACEMARK_KML)
        try:
            points = parse_kml(path)
        finally:
            os.unlink(path)
        _, lat, lon, _ = points[0]
        assert math.isclose(lat, 51.5074, rel_tol=1e-4)
        assert math.isclose(lon, -0.1276, rel_tol=1e-4)


# ─── calculate_segment_speeds ─────────────────────────────────────────────────


class TestCalculateSegmentSpeeds:
    def _make_points(self):
        return [
            (datetime(2024, 1, 15, 10, 0, 0), 51.5074, -0.1276, 10.0),
            (datetime(2024, 1, 15, 10, 0, 30), 51.5080, -0.1280, 11.0),
            (datetime(2024, 1, 15, 10, 1, 0), 51.5086, -0.1284, 12.0),
        ]

    def test_returns_n_minus_one_segments(self):
        pts = self._make_points()
        segs = calculate_segment_speeds(pts)
        assert len(segs) == len(pts) - 1

    def test_speed_is_positive(self):
        pts = self._make_points()
        for seg in calculate_segment_speeds(pts):
            assert seg["speed_kmh"] >= 0.0

    def test_single_point_returns_empty(self):
        pts = [(datetime(2024, 1, 15, 10, 0, 0), 51.5074, -0.1276, 10.0)]
        assert calculate_segment_speeds(pts) == []

    def test_duplicate_timestamp_skipped(self):
        pts = [
            (datetime(2024, 1, 15, 10, 0, 0), 51.5074, -0.1276, 10.0),
            (datetime(2024, 1, 15, 10, 0, 0), 51.5080, -0.1280, 11.0),  # same time
            (datetime(2024, 1, 15, 10, 0, 30), 51.5086, -0.1284, 12.0),
        ]
        segs = calculate_segment_speeds(pts)
        assert len(segs) == 1  # only the valid pair

    def test_stationary_point_speed_zero(self):
        pts = [
            (datetime(2024, 1, 15, 10, 0, 0), 51.5074, -0.1276, 10.0),
            (datetime(2024, 1, 15, 10, 0, 30), 51.5074, -0.1276, 10.0),
        ]
        segs = calculate_segment_speeds(pts)
        assert len(segs) == 1
        assert segs[0]["speed_kmh"] == 0.0

    def test_duration_and_distance_fields_present(self):
        pts = self._make_points()
        for seg in calculate_segment_speeds(pts):
            assert "duration_s" in seg
            assert "distance_m" in seg
            assert seg["duration_s"] == 30.0

    def test_speed_matches_manual_calculation(self):
        # 30 seconds between two points 83.25 m apart → 83.25/30*3.6 ≈ 9.99 km/h
        lat1, lon1 = 51.5074, -0.1276
        lat2, lon2 = 51.5080, -0.1280
        pts = [
            (datetime(2024, 1, 15, 10, 0, 0), lat1, lon1, 0.0),
            (datetime(2024, 1, 15, 10, 0, 30), lat2, lon2, 0.0),
        ]
        segs = calculate_segment_speeds(pts)
        expected_dist = haversine_distance(lat1, lon1, lat2, lon2)
        expected_speed = expected_dist / 30.0 * 3.6
        assert math.isclose(segs[0]["speed_kmh"], expected_speed, rel_tol=1e-6)


# ─── calculate_interval_speeds ────────────────────────────────────────────────


class TestCalculateIntervalSpeeds:
    def _make_points(self, n=10, step_seconds=10):
        """n points spaced step_seconds apart, moving slightly each time."""
        base = datetime(2024, 1, 15, 10, 0, 0)
        return [
            (
                base + timedelta(seconds=i * step_seconds),
                51.5074 + i * 0.0001,
                -0.1276 - i * 0.0001,
                10.0,
            )
            for i in range(n)
        ]

    def test_empty_on_single_point(self):
        pts = [(datetime(2024, 1, 15, 10, 0, 0), 51.5074, -0.1276, 10.0)]
        assert calculate_interval_speeds(pts, interval_seconds=30) == []

    def test_returns_correct_number_of_intervals(self):
        # 10 points × 10 s = 90 s total → ⌈90/30⌉ = 3 intervals
        pts = self._make_points(n=10, step_seconds=10)
        ivs = calculate_interval_speeds(pts, interval_seconds=30)
        assert len(ivs) == 3

    def test_avg_speed_non_negative(self):
        pts = self._make_points()
        for iv in calculate_interval_speeds(pts, interval_seconds=30):
            assert iv["avg_speed_kmh"] >= 0.0

    def test_interval_fields_present(self):
        pts = self._make_points()
        for iv in calculate_interval_speeds(pts, interval_seconds=30):
            for key in ("interval_start", "interval_end", "point_count",
                        "total_distance_m", "actual_duration_s", "avg_speed_kmh"):
                assert key in iv, f"Missing key: {key}"

    def test_stationary_track_speed_zero(self):
        base = datetime(2024, 1, 15, 10, 0, 0)
        pts = [
            (datetime(2024, 1, 15, 10, 0, i * 10), 51.5074, -0.1276, 10.0)
            for i in range(6)
        ]
        for iv in calculate_interval_speeds(pts, interval_seconds=30):
            assert iv["avg_speed_kmh"] == 0.0

    def test_interval_start_times_are_monotonic(self):
        pts = self._make_points(n=20, step_seconds=5)
        ivs = calculate_interval_speeds(pts, interval_seconds=30)
        starts = [iv["interval_start"] for iv in ivs]
        assert starts == sorted(starts)
