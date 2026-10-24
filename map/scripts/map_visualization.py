"""Shared native CaMa map backgrounds, projections and compact map axes.

Display utilities only: no observation statistics or model metrics.
"""
import io
import json
import math
import shutil
import subprocess
from dataclasses import dataclass
from pathlib import Path

import matplotlib.pyplot as plt
from matplotlib.colors import LogNorm
import numpy as np
from .calc_subbasin import params, read_grids, INPUT_NAMES, digest as source_digest, visualization_directory


@dataclass
class Background:
    rgba: np.ndarray
    extent: tuple
    rivers: np.ndarray
    sources: tuple
    land: np.ndarray = None


def river_segments(x, y, area, grid, threshold):
    nx, ny, step, west, east, south, north = grid
    land = np.isfinite(area) & (area > 0)
    linked = land & (area >= threshold) & (x >= 1) & (x <= nx) & (y >= 1) & (y <= ny)
    iy, ix = np.where(linked)
    dx, dy = x[iy, ix]-1, y[iy, ix]-1
    keep = land[dy, dx] & ((dx != ix) | (dy != iy))
    ix, iy, dx, dy = (v[keep] for v in (ix, iy, dx, dy))
    segments = np.stack([np.column_stack([west+(ix+.5)*step, north-(iy+.5)*step]),
                         np.column_stack([west+(dx+.5)*step, north-(dy+.5)*step])], axis=1)
    # Split global dateline crossings; never draw a line across the entire world.
    crossing = np.abs(segments[:, 1, 0]-segments[:, 0, 0]) > 180
    if np.isclose(east-west, 360) and crossing.any():
        split = []
        for first, last in segments[crossing]:
            adjusted = last[0]-np.sign(last[0]-first[0])*360
            edge = east if adjusted > first[0] else west
            latitude = first[1]+(last[1]-first[1])*(edge-first[0])/(adjusted-first[0])
            other = west if edge == east else east
            split.extend([[first, [edge, latitude]], [[other, latitude], last]])
        segments = np.concatenate([segments[~crossing], np.asarray(split)])
    return segments


def load_background(map_dir, subbasin_file='subbasin.bin', river_min_uparea_km2=50000., gray_min=.3, gray_max=.7):
    directory = visualization_directory(map_dir); mask = Path(subbasin_file)
    if not mask.is_absolute(): mask = directory/mask
    visualization_directory(mask.parent)
    required = [directory/name for name in INPUT_NAMES] + [mask, mask.with_suffix('.json')]
    missing = [str(path) for path in required if not path.is_file()]
    if missing:
        raise FileNotFoundError('Missing visualization map resources (VIS_MAP_DIR): ' + ', '.join(missing))
    grid = params(directory/'params.txt'); nx, ny, _, west, east, south, north = grid
    x, y, area = read_grids(directory, nx, ny)  # native north-first, float32 km2
    sidecar = mask.with_suffix('.json'); meta = json.loads(sidecar.read_text())
    if any(source_digest(directory/name) != meta['input_sha256'][name] for name in INPUT_NAMES):
        raise ValueError('Sub-basin map inputs changed; rerun map/s11-subbasin_map.sh')
    if source_digest(mask) != meta['subbasin_sha256'] or mask.name != meta['subbasin_file']:
        raise ValueError('Sub-basin mask/metadata mismatch; rerun map/s11-subbasin_map.sh')
    if mask.stat().st_size != 4*nx*ny: raise ValueError('Invalid sub-basin mask size')
    ids = np.fromfile(mask, '<i4').reshape(ny, nx)
    areas = np.asarray(meta['outlet_uparea_km2'], dtype=float)
    if len(areas) != meta['total_subbasins']+1 or np.any(ids < 0) or np.any(ids >= len(areas)):
        raise ValueError('Invalid sub-basin IDs/outlet metadata')
    land = np.isfinite(area) & (area > 0); assigned = ids > 0
    if np.any(assigned & ~land) or np.any(~np.isfinite(areas[ids[assigned]])) or np.any(areas[ids[assigned]] <= 0):
        raise ValueError('Invalid assigned sub-basin area/land')
    rgba = np.ones((ny, nx, 4), dtype=np.float32); rgba[land, :3] = .88
    if assigned.any():
        outlet_area = areas[ids[assigned]]; low = outlet_area.min(); high = outlet_area.max()
        norm = LogNorm(low, high if high > low else low*1.01)
        shade = gray_max-(gray_max-gray_min)*norm(outlet_area)
        rgba[assigned, :3] = np.asarray(shade)[:, None]
    sources = (*(directory/name for name in INPUT_NAMES), mask, sidecar)
    return Background((rgba*255).round().astype('uint8'), (west, east, south, north),
                      river_segments(x, y, area, grid, river_min_uparea_km2), sources, land)


@dataclass
class Projection:
    name: str = 'robinson'
    central_longitude: float = 0.

    def __post_init__(self):
        if self.name not in ('robinson', 'platecarree'):
            raise ValueError('MAP_PROJECTION must be robinson or platecarree')
        if not np.isfinite(self.central_longitude) or not -180 <= self.central_longitude <= 180:
            raise ValueError('MAP_CENTRAL_LONGITUDE must be between -180 and 180')
        if self.name == 'robinson' and not shutil.which('proj'):
            raise ValueError('Robinson requires the PROJ proj executable on PATH; install PROJ or use platecarree')
        self.version = (subprocess.run([shutil.which('proj')],capture_output=True,text=True).stderr.splitlines()[0]
                        if self.name == 'robinson' else 'identity longitude/latitude')

    def relative_longitude(self, longitude):
        delta = np.asarray(longitude)-self.central_longitude
        wrapped = (delta+180) % 360-180
        return np.where((wrapped == -180) & (delta > 0), 180., wrapped)

    def _proj(self, points, inverse=False):
        shape = np.shape(points); points = np.asarray(points, dtype=float).reshape(-1, 2)
        if not len(points): return points.reshape(shape)
        stream = io.StringIO(); np.savetxt(stream, points, fmt='%.10f')
        command = [shutil.which('proj'), '+proj=robin', '+R=6371000', '-f', '%.10f']
        if inverse: command.append('-I')
        result = subprocess.run(command, input=stream.getvalue(), capture_output=True, text=True, check=True)
        # PROJ represents positions outside the globe by '* *'.
        converted = np.fromstring(result.stdout.replace('*', 'nan'), sep=' ')
        if converted.size != points.size: raise ValueError('Unexpected PROJ coordinate output')
        return converted.reshape(shape)

    def forward(self, points):
        points = np.array(points, dtype=float, copy=True)
        points[..., 0] = self.relative_longitude(points[..., 0])
        return self._proj(points) if self.name == 'robinson' else points

    def inverse(self, points):
        result = self._proj(points, inverse=True) if self.name == 'robinson' else np.array(points, dtype=float, copy=True)
        result[..., 0] = (result[..., 0]+self.central_longitude+180) % 360-180
        return result


@dataclass
class MapView:
    rgba: np.ndarray
    extent: tuple
    rivers: np.ndarray
    coordinates: dict
    projection: Projection
    crop_mode: str


def projected_rivers(segments, projection):
    """Split at the chosen longitude seam before projecting connected segments."""
    segments = np.array(segments, copy=True)
    if not segments.size: return segments
    segments[..., 0] = projection.relative_longitude(segments[..., 0])
    crossing = np.abs(segments[:, 1, 0]-segments[:, 0, 0]) > 180
    pieces = list(segments[~crossing])
    for first, last in segments[crossing]:
        end = last[0]-np.sign(last[0]-first[0])*360
        edge = 180. if end > first[0] else -180.
        latitude = first[1]+(last[1]-first[1])*(edge-first[0])/(end-first[0])
        pieces.extend([[first, [edge, latitude]], [[-edge, latitude], last]])
    relative = np.asarray(pieces)
    return projection._proj(relative) if projection.name == 'robinson' else relative


def project_background(background, station_coordinates, map_projection='robinson',
                       crop_mode='land_optimized', crop_margin=.005, central_longitude=0., map_limits=None):
    """One shared view: crop in projection units and inverse-warp the native raster.

    Bounds protect all native land-cell corners plus all observation coordinates,
    independent of metric selection. Padding never reinstates an entire ocean edge
    just because 3% of the world is larger than the remaining ocean margin.
    """
    if crop_mode not in ('land_optimized', 'full'): raise ValueError('MAP_CROP_MODE must be land_optimized or full')
    if not np.isfinite(crop_margin) or not 0 <= crop_margin <= .5: raise ValueError('MAP_CROP_MARGIN must be between 0 and 0.5')
    projection = Projection(map_projection, central_longitude)
    west, east, south, north = background.extent; ny, nx = background.rgba.shape[:2]
    dx, dy = (east-west)/nx, (north-south)/ny
    global_map = np.isclose(east-west, 360)
    # Sample the native domain boundary, including the longitude seam and equator.
    longitude = np.linspace(central_longitude-180, central_longitude+180, 721) if global_map else np.linspace(west,east,721)
    latitude = np.linspace(south, north, 361)
    outline = np.concatenate([np.column_stack([longitude, np.full(721, lat)]) for lat in [south,north,np.clip(0,south,north)]]+
                             [np.column_stack([np.full(361, lon),latitude]) for lon in [longitude[0],longitude[-1]]])
    border = projection.forward(outline)
    full = np.array([border[:,0].min(),border[:,0].max(),border[:,1].min(),border[:,1].max()])
    land = background.land if background.land is not None else np.any(background.rgba[...,:3] < 255, axis=-1)
    interior = land.copy()
    interior[1:,:] &= land[:-1,:]; interior[:-1,:] &= land[1:,:]
    interior[:,1:] &= land[:,:-1]; interior[:,:-1] &= land[:,1:]
    interior[[0,-1],:] = False; interior[:,[0,-1]] = False
    iy, ix = np.where(land & ~interior)
    corners = np.concatenate([np.column_stack([west+(ix+ox)*dx, north-(iy+oy)*dy])
                              for ox,oy in [(0,0),(0,1),(1,0),(1,1)]])
    ids = list(station_coordinates)
    station_points = np.array([station_coordinates[i] for i in ids]).reshape(-1,2)
    projected_stations = projection.forward(station_points)
    protected = projection.forward(corners) if corners.size else border
    if global_map:
        # A land cell can straddle a non-native seam between its corners. Protect
        # both map edges at that meridian, including interior continental cells.
        seam = (central_longitude+180-west) % 360+west
        col = int(np.floor((seam-west)/dx)) % nx
        seam_rows = np.flatnonzero(land[:,col] | land[:,(col-1)%nx])
        seam_points = np.concatenate([np.column_stack([np.full(len(seam_rows),central_longitude+side),
                                      north-(seam_rows+oy)*dy]) for side in (-180,180) for oy in (0,1)])
        protected = np.concatenate([protected,projection.forward(seam_points)])
    protected = np.concatenate([protected,projected_stations])
    guard = np.array([protected[:,0].min(),protected[:,0].max(),protected[:,1].min(),protected[:,1].max()])
    if crop_mode == 'full': limits = full.copy()
    else:
        padding = crop_margin*np.array([guard[1]-guard[0]]*2+[guard[3]-guard[2]]*2)
        available = np.maximum([guard[0]-full[0],full[1]-guard[1],guard[2]-full[2],full[3]-guard[3]],0)
        # Keep half the safe ocean clearance when the requested margin is larger.
        padding = np.minimum(padding,available/2)
        limits = guard+padding*np.array([-1,1,-1,1])
    if map_limits is not None:
        if len(map_limits)!=4 or not np.isfinite(map_limits).all() or map_limits[0]>=map_limits[1] or map_limits[2]>=map_limits[3]:
            raise ValueError('MAP_LIMITS needs xmin xmax ymin ymax in projection coordinates')
        limits = np.asarray(map_limits,dtype=float)
    # User limits may reduce ocean padding, but never hide land or stations.
    limits[[0,2]] = np.minimum(limits[[0,2]],guard[[0,2]])
    limits[[1,3]] = np.maximum(limits[[1,3]],guard[[1,3]])
    if projection.name == 'platecarree' and crop_mode == 'full' and central_longitude == 0 and map_limits is None and np.allclose(limits,full):
        raster = background.rgba
    else:
        width = min(1600,max(64,nx)); height = min(2000,max(32,round(width*(limits[3]-limits[2])/(limits[1]-limits[0]))))
        xx = limits[0]+(np.arange(width)+.5)*(limits[1]-limits[0])/width
        yy = limits[3]-(np.arange(height)+.5)*(limits[3]-limits[2])/height
        points = np.stack(np.meshgrid(xx,yy),axis=-1)
        geographic = projection.inverse(points)
        finite = np.isfinite(geographic).all(axis=-1)
        raster = np.full((height,width,4),255,dtype='uint8')
        lon,lat = geographic[finite].T
        if global_map: lon = (lon-west) % 360+west
        col = np.floor((lon-west)/dx).astype(int); row = np.floor((north-lat)/dy).astype(int)
        good = (col>=0)&(col<nx)&(row>=0)&(row<ny)
        output_indices = np.flatnonzero(finite)[good]
        raster.reshape(-1,4)[output_indices] = background.rgba[row[good],col[good]]
    return MapView(raster,tuple(limits),projected_rivers(background.rivers,projection),
                   dict(zip(ids,projected_stations)),projection,crop_mode)


def compact_map_axes(extent, panel_count, columns, *, panel_height=3.55,
                     max_panel_width=5.4, panel_gap=-.5, colorbar_fraction=.68):
    """Explicit equal-aspect boxes with centered bars; negative gaps share ocean margins."""
    rows = math.ceil(panel_count/columns)
    visible_aspect = (extent[1]-extent[0])/(extent[3]-extent[2])
    map_height = min(panel_height, max_panel_width/visible_aspect)
    map_width = map_height*visible_aspect
    # Allow a slight overlap in projected ocean margins. Maps have transparent
    # ocean pixels and transparent axes, so later panels do not erase an earlier
    # panel's land. Keep colorbars fully within their own map footprints.
    gap = panel_gap if columns > 1 else 0.
    side, header, footer = .055, .25, .43
    title_space, bar_gap, bar_height, label_space = .18, .085, .085, .23
    row_height = title_space+map_height+bar_gap+bar_height+label_space
    row_gap = .20
    height = header+footer+rows*row_height+(rows-1)*row_gap
    content_width = columns*map_width+(columns-1)*gap
    width = content_width+2*side
    # In single-column mode a non-map spacer makes the page landscape without
    # changing the projected image aspect or adding empty axes within the map.
    if columns == 1: width = max(width, height*1.10)
    left_margin = (width-content_width)/2
    fig = plt.figure(figsize=(width,height))
    map_axes = []; bar_axes = []
    for i in range(panel_count):
        row,column = divmod(i,columns)
        x = left_margin+column*(map_width+gap)
        top = height-header-row*(row_height+row_gap)-title_space
        bottom = top-map_height
        ax = fig.add_axes([x/width,bottom/height,map_width/width,map_height/height])
        ax.set_facecolor('none')
        ax.patch.set_alpha(0)
        map_axes.append(ax)
        bar_width = colorbar_fraction*map_width
        bar_x = x+(map_width-bar_width)/2
        bar_axes.append(fig.add_axes([bar_x/width,(bottom-bar_gap-bar_height)/height,
                                     bar_width/width,bar_height/height]))
    return fig, map_axes, bar_axes
