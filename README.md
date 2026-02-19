# KML Average Speed Calculator

A Python 3.9 command-line tool for digital forensic practitioners and law enforcement to analyse GPS tracks from KML files.

## Features

- Parses KML files containing GPS coordinates and timestamps
  - Supports `gx:Track` (Google Earth extended format)
  - Supports `Placemark` + `TimeStamp` + `Point` format
- Calculates speed between each consecutive coordinate pair using the Haversine formula on WGS-84
- Aggregates average speed over configurable time windows (default: **30 seconds**)
- Generates a professional PDF report suitable for law enforcement and forensic use

## Requirements

- Python 3.9+
- reportlab

## Installation

```bash
pip install -r requirements.txt
```

## Usage

```bash
python kml_speed_calculator.py <input.kml> <output.pdf> [--interval SECONDS]
```

### Arguments

| Argument | Description |
|----------|-------------|
| `kml_file` | Path to the input KML file |
| `output_pdf` | Path for the output PDF report |
| `--interval SECONDS` | Window size for interval speed aggregation (default: 30) |

### Examples

```bash
# Default 30-second intervals
python kml_speed_calculator.py sample.kml report.pdf

# 60-second intervals
python kml_speed_calculator.py journey.kml report.pdf --interval 60
```

## Supported KML Formats

**1. Google Earth `gx:Track`**

```xml
<gx:Track xmlns:gx="http://www.google.com/kml/ext/2.2">
  <when>2024-01-15T10:00:00Z</when>
  <when>2024-01-15T10:00:30Z</when>
  <gx:coord>-0.1276 51.5074 10.0</gx:coord>
  <gx:coord>-0.1280 51.5080 11.0</gx:coord>
</gx:Track>
```

**2. `Placemark` with `TimeStamp`**

```xml
<Placemark>
  <TimeStamp><when>2024-01-15T10:00:00Z</when></TimeStamp>
  <Point><coordinates>-0.1276,51.5074,10</coordinates></Point>
</Placemark>
```

## PDF Report Contents

The generated report includes:

1. **File & Journey Summary** — source file, total points, start/end time, total distance, overall average speed, max/min speeds
2. **Interval Speed Analysis** — average speed table for each N-second window
3. **Segment-by-Segment Detail** — speed between every consecutive GPS point pair

## Running Tests

```bash
python -m pytest tests/ -v
```

## Speed Calculation Method

Distance is calculated using the **Haversine formula** on the WGS-84 ellipsoid (Earth radius 6,371,000 m). Speed is derived as:

```
speed (km/h) = (distance_metres / duration_seconds) × 3.6
```

For interval windows, the average speed is calculated as total distance over actual elapsed time within the window (not a mean of segment speeds), giving a true time-weighted average.
