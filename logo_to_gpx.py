import svgpathtools
import networkx as nx
import osmnx as ox
import gpxpy
import gpxpy.gpx
import numpy as np
import argparse
import sys
import math

def parse_svg(svg_path):
    # svg2paths returns a list of paths and a list of attributes
    try:
        paths, attributes = svgpathtools.svg2paths(svg_path)
        return paths
    except Exception as e:
        print(f"Error reading SVG: {e}")
        sys.exit(1)

def get_projection(center_lat, center_lon):
    """
    Returns a function that converts (x_meters, y_meters) to (lat, lon)
    using a simple equirectangular projection centered at center_lat/lon.
    """
    R = 6378137  # Earth radius in meters
    cos_lat = math.cos(math.radians(center_lat))
    
    def to_latlon(x, y):
        # x is Easting, y is Northing (relative to center)
        d_lat = math.degrees(y / R)
        d_lon = math.degrees(x / (R * cos_lat))
        return center_lat + d_lat, center_lon + d_lon
    
    return to_latlon

def process_logo(svg_file, center_lat, center_lon, width_meters, target_length_km, output_file):
    print(f"--- Logo Projection Script ---")
    print(f"Input SVG: {svg_file}")
    print(f"Target Center: {center_lat}, {center_lon}")
    
    # 1. Parse SVG
    paths = parse_svg(svg_file)
    print(f"Found {len(paths)} paths in SVG.")

    # 2. Analyze SVG bounding box and total length
    min_x, max_x = float('inf'), float('-inf')
    min_y, max_y = float('inf'), float('-inf')
    
    valid_paths = []
    total_svg_length = 0
    
    for path in paths:
        path_len = path.length()
        if path_len > 1e-3: # Filter tiny paths
            valid_paths.append(path)
            bbox = path.bbox() # (xmin, xmax, ymin, ymax)
            min_x = min(min_x, bbox[0])
            max_x = max(max_x, bbox[1])
            min_y = min(min_y, bbox[2])
            max_y = max(max_y, bbox[3])
            total_svg_length += path_len

    if not valid_paths:
        print("No valid paths found in SVG.")
        return

    svg_width = max_x - min_x
    svg_height = max_y - min_y
    
    if svg_width == 0:
        print("SVG width is 0.")
        return

    # Calculate scale
    if target_length_km:
        target_length_meters = target_length_km * 1000
        # Total length = total_svg_length * scale
        # scale = Total length / total_svg_length
        scale = target_length_meters / total_svg_length
        width_meters = svg_width * scale
        print(f"Target Length: {target_length_km} km")
        print(f"Calculated Width: {width_meters:.0f} meters")
    else:
        print(f"Target Width: {width_meters} meters")
        # Scale factor: how many meters per SVG unit
        scale = width_meters / svg_width
    
    height_meters = svg_height * scale
    estimated_total_length = total_svg_length * scale
    
    print(f"SVG Bounds: x[{min_x:.2f}, {max_x:.2f}], y[{min_y:.2f}, {max_y:.2f}]")
    print(f"SVG Dimensions: {svg_width:.2f} x {svg_height:.2f}")
    print(f"Projected Size: {width_meters:.0f}m x {height_meters:.0f}m")
    print(f"Estimated Total Track Length: {estimated_total_length/1000:.2f} km")

    # 3. Project SVG paths to Lat/Lon points
    to_latlon = get_projection(center_lat, center_lon)
    center_svg_x = (min_x + max_x) / 2
    center_svg_y = (min_y + max_y) / 2
    
    projected_paths_coords = []
    
    # Sample rate: approximate distance in meters between samples
    sample_dist_meters = 20
    sample_step_svg = sample_dist_meters / scale
    
    print(f"Sampling paths every ~{sample_dist_meters} meters...")
    
    for path in valid_paths:
        path_len = path.length()
        num_samples = max(2, int(path_len / sample_step_svg))
        
        coords = []
        for i in range(num_samples + 1):
            t = i / num_samples
            point = path.point(t)
            
            # SVG Coordinate System:
            # x increases right
            # y increases down
            
            # Map Coordinate System (relative to center):
            # x (East) increases right
            # y (North) increases up
            
            # Transform:
            x_rel = (point.real - center_svg_x) * scale
            y_rel = -(point.imag - center_svg_y) * scale # Negate Y to flip
            
            lat, lon = to_latlon(x_rel, y_rel)
            coords.append((lat, lon))
        
        projected_paths_coords.append(coords)

    # 4. Download Street Network
    print("Downloading walkable street network...")
    
    # Calculate center and radius for the download
    # We use graph_from_point to avoid bounding box order confusion (osmnx v2 changes)
    all_lats = [p[0] for path in projected_paths_coords for p in path]
    all_lons = [p[1] for path in projected_paths_coords for p in path]
    
    if not all_lats:
        print("No points projected.")
        return

    avg_lat = float(np.mean(all_lats))
    avg_lon = float(np.mean(all_lons))
    
    # Calculate necessary radius
    # Distance from center to furthest point
    max_dist = 0
    for lat, lon in zip(all_lats, all_lons):
        # Rough haversine or euclidean approx on degrees is fine for download buffer
        # 1 deg lat ~ 111km, 1 deg lon ~ 74km at 48deg
        dy = (lat - avg_lat) * 111320
        dx = (lon - avg_lon) * 111320 * math.cos(math.radians(avg_lat))
        d = math.sqrt(dx*dx + dy*dy)
        if d > max_dist:
            max_dist = d
            
    buffer_dist = 500 # 500m buffer
    download_dist = max_dist + buffer_dist
    
    print(f"Downloading graph centered at ({avg_lat:.4f}, {avg_lon:.4f}) with radius {download_dist:.0f}m")
    
    try:
        G = ox.graph_from_point((avg_lat, avg_lon), dist=download_dist, network_type='walk')
    except Exception as e:
        print(f"Error downloading graph: {e}")
        return

    print(f"Graph loaded with {len(G.nodes)} nodes and {len(G.edges)} edges.")

    # 5. Snap to Network and Route
    print("Snapping and routing...")
    gpx = gpxpy.gpx.GPX()
    gpx.name = "Stade Toulousain Logo Trace"
    gpx.description = "Generated by Agent Mode"
    
    for i, path_coords in enumerate(projected_paths_coords):
        if len(path_coords) < 2:
            continue
            
        gpx_track = gpxpy.gpx.GPXTrack(name=f"Path {i+1}")
        gpx.tracks.append(gpx_track)
        gpx_segment = gpxpy.gpx.GPXTrackSegment()
        gpx_track.segments.append(gpx_segment)
        
        lats = [p[0] for p in path_coords]
        lons = [p[1] for p in path_coords]
        
        # Find nearest nodes for all points
        nodes = ox.nearest_nodes(G, lons, lats)
        
        # Clean up consecutive duplicates
        route_nodes = []
        if nodes.any():
            route_nodes.append(nodes[0])
            for node in nodes[1:]:
                if node != route_nodes[-1]:
                    route_nodes.append(node)
        
        # Calculate shortest paths between consecutive nodes
        for j in range(len(route_nodes) - 1):
            u = route_nodes[j]
            v = route_nodes[j+1]
            
            try:
                # Weight by length to find shortest path
                path_segment = nx.shortest_path(G, u, v, weight='length')
                
                # Add points
                for k, node_id in enumerate(path_segment):
                    # Avoid duplicating the connection point (last of prev, first of next)
                    # But GPX segments are lists of points, duplication is fine or filtered
                    if k == 0 and len(gpx_segment.points) > 0:
                        continue # Skip first point if it's same as last point
                    
                    node = G.nodes[node_id]
                    gpx_segment.points.append(gpxpy.gpx.GPXTrackPoint(node['y'], node['x']))
                    
            except nx.NetworkXNoPath:
                # If no path (disjoint graph?), just draw a straight line
                print(f"  Warning: No path between nodes {u} and {v}")
                node_v = G.nodes[v]
                gpx_segment.points.append(gpxpy.gpx.GPXTrackPoint(node_v['y'], node_v['x']))

    # 6. Save
    print(f"Saving GPX to {output_file}...")
    with open(output_file, "w") as f:
        f.write(gpx.to_xml())
    print("Done!")

if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Project SVG logo onto street map")
    parser.add_argument("--svg", required=True, help="Input SVG file")
    parser.add_argument("--lat", type=float, default=48.8584, help="Center Latitude (default: Eiffel Tower)")
    parser.add_argument("--lon", type=float, default=2.2945, help="Center Longitude (default: Eiffel Tower)")
    parser.add_argument("--width", type=float, default=3000, help="Width of the logo in meters (default: 3000)")
    parser.add_argument("--length", type=float, help="Target total length of the track in km (overrides width)")
    parser.add_argument("--output", default="output.gpx", help="Output GPX file")
    
    args = parser.parse_args()
    
    process_logo(args.svg, args.lat, args.lon, args.width, args.length, args.output)
