# Etch-A-Street

Etch-A-Street is a tool that projects an SVG file (logo, drawing) onto the real-world street network to create GPX tracks. Perfect for GPS Art (Strava Art).

It downloads OpenStreetMap data, projects the vector drawing to specific geographic coordinates, and "snaps" the path to the nearest walkable streets.

## Installation

1. Clone the project.
2. Install dependencies:

```bash
pip install -r requirements.txt
```

## Usage

The main script is `logo_to_gpx.py`.

```bash
python logo_to_gpx.py --svg <SVG_FILE> [OPTIONS]
```

### Examples

**Basic usage (defaults to Eiffel Tower center):**

```bash
python logo_to_gpx.py --svg my_logo.svg
```

**Project at a specific location (e.g., Toulouse Capitol) with a 2km width:**

```bash
python logo_to_gpx.py --svg st.svg --lat 43.6045 --lon 1.4442 --width 2000 --output toulouse.gpx
```

**Target a specific total track length (e.g., 42km for a marathon):**
The tool will adjust the logo size so the final track length approximates the requested distance.

```bash
python logo_to_gpx.py --svg st.svg --lat 43.6045 --lon 1.4442 --length 42 --output marathon_logo.gpx
```

### Options

| Option | Description | Default |
|--------|-------------|--------|
| `--svg` | Path to input SVG file (required) | - |
| `--lat` | Center Latitude | 48.8584 (Paris) |
| `--lon` | Center Longitude | 2.2945 (Paris) |
| `--width` | Physical width of the logo in meters | 3000 |
| `--length` | Target total track length in km (overrides `--width`) | - |
| `--output` | Output GPX filename | output.gpx |

## How it works

1. **SVG Parsing**: Reads paths from the vector file.
2. **Projection**: Transforms SVG coordinates to GPS coordinates around the center point.
3. **Street Snapping**: Downloads the walking network via OSMnx and calculates the shortest path between projected points to follow existing streets.
4. **Export**: Generates the GPX file.

## Next Features / Roadmap

Ideas to improve the script:
- [ ] **Web Interface**: Create a Streamlit or Gradio app for easy usage without CLI.
- [ ] **Map Preview**: Generate an HTML map (Folium/Leaflet) to visualize the result before exporting.
- [ ] **Network Selection**: Add argument to choose network type (walk, bike, drive).
- [ ] **Gap Handling**: Better handling of disjoint graph components (avoiding straight lines jumping over buildings/rivers if a bridge is nearby).
- [ ] **Loop Closing**: Option to force the track to return to the start point efficiently.
