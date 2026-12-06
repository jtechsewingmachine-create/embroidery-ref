# Ink/Stitch parameters and defaults (v3.3.0)

Generated with `python tools/inkstitch_params.py <inkstitch>/lib/elements` from tag v3.3.0 (31 Jul 2026).
Identical values on main as of 2026-12-05 (commit 026e5bb). "(none)" = no static default; the code computes one or the feature is off.
Global defaults (lib/utils/settings.py): min_stitch_len_mm 0.1, collapse_len_mm (minimum jump) 3, min_satin_stroke_width_mm 1.

| File | Group | Param | Label | Unit | Default |
| --- | --- | --- | --- | --- | --- |
| clone.py |  | clone | Clone |  | True |
| clone.py |  | angle | Custom fill angle | deg | (none) |
| clone.py |  | flip_angle | Flip angle |  | False |
| element.py |  | min_stitch_length_mm | Minimum stitch length | mm | None |
| element.py |  | min_jump_stitch_length_mm | Minimum jump stitch length | mm | None |
| element.py |  | ties | Allow lock stitches |  | 0 |
| element.py |  | force_lock_stitches | Force lock stitches |  | False |
| element.py |  | lock_start | Tack stitch |  | half_stitch |
| element.py |  | lock_custom_start | Custom path |  |  |
| element.py |  | lock_start_scale_mm | Scale tack stitch | mm | 0.7 |
| element.py |  | lock_start_scale_percent | Scale tack stitch | % | 100 |
| element.py |  | lock_end | Lock stitch |  | half_stitch |
| element.py |  | lock_custom_end | Custom path |  |  |
| element.py |  | lock_end_scale_mm | Scale lock stitch | mm | 0.7 |
| element.py |  | lock_end_scale_percent | Scale lock stitch | % | 100 |
| element.py |  | trim_after | Trim After |  | False |
| element.py |  | stop_after | Stop After |  | False |
| fill_stitch.py |  | fill | Fill stitching |  | True |
| fill_stitch.py |  | fill_method | Fill method |  | 0 |
| fill_stitch.py |  | guided_fill_strategy | Guided Fill Strategy |  | 0 |
| fill_stitch.py |  | contour_strategy | Contour Fill Strategy |  | 0 |
| fill_stitch.py |  | join_style | Join Style |  | 0 |
| fill_stitch.py |  | avoid_self_crossing | Avoid self-crossing |  | False |
| fill_stitch.py |  | clockwise | Clockwise |  | True |
| fill_stitch.py |  | meander_pattern | Meander Pattern |  | 0 |
| fill_stitch.py |  | meander_angle | Meander pattern angle | degrees | 0 |
| fill_stitch.py |  | meander_scale_percent | Meander pattern scale | % | 100 |
| fill_stitch.py |  | clip | Clip path |  | False |
| fill_stitch.py |  | smoothness_mm | Smoothness | mm | 0 |
| fill_stitch.py |  | expand_mm | Expand | mm | 0 |
| fill_stitch.py |  | gap_fill_rows | Gap Filling | rows | 0 |
| fill_stitch.py |  | angle | Angle of lines of stitches | deg | 0 |
| fill_stitch.py |  | guided_fill_angle | Guide copy angle | deg | None |
| fill_stitch.py |  | tartan_angle | Angle of lines of stitches | deg | -45 |
| fill_stitch.py |  | max_stitch_length_mm | Maximum fill stitch length | mm | 4.0 |
| fill_stitch.py |  | row_spacing_mm | Spacing between rows | mm | 0.25 |
| fill_stitch.py |  | end_row_spacing_mm | End row spacing | mm | None |
| fill_stitch.py |  | stitch_position_method | Stitch position method |  | 0 |
| fill_stitch.py |  | staggers | Stagger rows this many times before repeating |  | 4 |
| fill_stitch.py |  | skip_last | Skip last stitch in each row |  | False |
| fill_stitch.py |  | flip | Flip fill (start right-to-left) |  | False |
| fill_stitch.py |  | reverse | Reverse fill |  | False |
| fill_stitch.py |  | stop_at_ending_point | Stop at ending point |  | False |
| fill_stitch.py |  | underpath | Underpath |  | True |
| fill_stitch.py |  | running_stitch_length_mm | Running stitch length | mm | 2.5 |
| fill_stitch.py |  | running_stitch_tolerance_mm | Running stitch tolerance | mm | 0.1 |
| fill_stitch.py |  | enable_random_stitch_length | Randomize stitch length |  | False |
| fill_stitch.py |  | random_stitch_length_jitter_percent | Random stitch length jitter | ± % | 10 |
| fill_stitch.py |  | repeats | Repeats |  | 1 |
| fill_stitch.py |  | bean_stitch_repeats | Bean stitch number of repeats |  | 0 |
| fill_stitch.py |  | zigzag_spacing_mm | Zig-zag spacing (peak-to-peak) | mm | 0 |
| fill_stitch.py |  | zigzag_width_mm | Zig-zag width | mm | 3 |
| fill_stitch.py |  | rows_per_thread | Rows per tartan thread |  | 2 |
| fill_stitch.py |  | herringbone_width_mm | Herringbone width | mm | 0 |
| fill_stitch.py |  | pull_compensation_mm | Pull compensation | mm (each side) | 0 |
| fill_stitch.py |  | pull_compensation_percent | Pull compensation percentage | % (each side) | 0 |
| fill_stitch.py | Fill Underlay | fill_underlay | Underlay |  | True |
| fill_stitch.py | Fill Underlay | fill_underlay_angle | Fill angle | deg | (none) |
| fill_stitch.py | Fill Underlay | fill_underlay_row_spacing_mm | Row spacing | mm | (none) |
| fill_stitch.py | Fill Underlay | fill_underlay_max_stitch_length_mm | Max stitch length | mm | (none) |
| fill_stitch.py | Fill Underlay | fill_underlay_inset_mm | Inset | mm | 0 |
| fill_stitch.py | Fill Underlay | fill_underlay_skip_last | Skip last stitch in each row |  | False |
| fill_stitch.py | Fill Underlay | underlay_underpath | Underpath |  | True |
| fill_stitch.py |  | random_seed | Random seed |  |  |
| fill_stitch.py |  | cross_stitch_method | Cross stitch method |  | 0 |
| fill_stitch.py |  | cross_thread_count | Thread count |  | 4 |
| fill_stitch.py |  | pattern_size_mm | Pattern size | mm (x y) | 3 |
| fill_stitch.py |  | canvas_grid_origin | Align grid with canvas |  | True |
| fill_stitch.py |  | cross_offset_mm | Grid Offset | mm (x y) | 0 |
| fill_stitch.py |  | cross_rotation | Grid Rotation | deg | 0 |
| fill_stitch.py |  | fill_coverage | Fill coverage | % | 50 |
| fill_stitch.py |  | max_cross_stitch_length_mm | Maximum stitch length | mm | 11.0 |
| satin_column.py |  | satin_column | Custom satin column |  | (none) |
| satin_column.py |  | satin_method | Method |  | 0 |
| satin_column.py |  | random_width_decrease_percent | Random percentage of satin width decrease | % (each side) | 0 |
| satin_column.py |  | random_width_increase_percent | Random percentage of satin width increase | % (each side) | 0 |
| satin_column.py |  | random_zigzag_spacing_percent | Random zig-zag spacing percentage | ± % | 0 |
| satin_column.py |  | split_method | Split Method |  | 0 |
| satin_column.py |  | max_stitch_length_mm | Maximum stitch length | mm | (none) |
| satin_column.py |  | random_split_jitter_percent | Random jitter for split stitches | ± % | 0 |
| satin_column.py |  | random_split_phase | Random phase for split stitches |  | False |
| satin_column.py |  | min_random_split_length_mm | Minimum length for random-phase split | mm |  |
| satin_column.py |  | split_staggers | Stagger split stitches this many times before repeating |  | 4 |
| satin_column.py |  | short_stitch_inset | Short stitch inset | % | 15 |
| satin_column.py |  | short_stitch_distance_mm | Short stitch distance | mm | 0.25 |
| satin_column.py |  | zigzag_spacing_mm | Zig-zag spacing (peak-to-peak) | mm/cycle | 0.4 |
| satin_column.py |  | pull_compensation_percent | Pull compensation percentage | % (each side) | 0 |
| satin_column.py |  | pull_compensation_mm | Pull compensation | mm (each side) | 0 |
| satin_column.py |  | push_compensation_mm | Push compensation | mm (each side) | 0 |
| satin_column.py |  | reverse_rails | Reverse rails |  | automatic |
| satin_column.py |  | swap_satin_rails | Swap rails |  | false |
| satin_column.py |  | running_stitch_length_mm | Running stitch length | mm | 2.5 |
| satin_column.py |  | running_stitch_tolerance_mm | Running stitch tolerance | mm | 0.1 |
| satin_column.py |  | running_stitch_position | Running Stitch Position | % | 50 |
| satin_column.py |  | start_at_nearest_point | Start at nearest point |  | True |
| satin_column.py |  | end_at_nearest_point | End at nearest point |  | True |
| satin_column.py | Contour Underlay | contour_underlay | Contour underlay |  | (none) |
| satin_column.py | Contour Underlay | contour_underlay_stitch_length_mm | Stitch length | mm | 3 |
| satin_column.py | Contour Underlay | contour_underlay_stitch_tolerance_mm | Stitch tolerance | mm | 0.2 |
| satin_column.py | Contour Underlay | contour_underlay_inset_mm | Inset distance (fixed) | mm (each side) | 0.4 |
| satin_column.py | Contour Underlay | contour_underlay_inset_percent | Inset distance (proportional) | % (each side) | 0 |
| satin_column.py | Center-Walk Underlay | center_walk_underlay | Center-walk underlay |  | (none) |
| satin_column.py | Center-Walk Underlay | center_walk_underlay_stitch_length_mm | Stitch length | mm | 3 |
| satin_column.py | Center-Walk Underlay | center_walk_underlay_stitch_tolerance_mm | Stitch tolerance | mm | 0.2 |
| satin_column.py | Center-Walk Underlay | center_walk_underlay_repeats | Repeats |  | 2 |
| satin_column.py | Center-Walk Underlay | center_walk_underlay_position | Position | % | 50 |
| satin_column.py | Zig-zag Underlay | zigzag_underlay | Zig-zag underlay |  | (none) |
| satin_column.py | Zig-zag Underlay | zigzag_underlay_spacing_mm | Zig-Zag spacing (peak-to-peak) | mm | 3 |
| satin_column.py | Zig-zag Underlay | zigzag_underlay_inset_mm | Inset amount (fixed) | mm (each side) |  |
| satin_column.py | Zig-zag Underlay | zigzag_underlay_inset_percent | Inset amount (proportional) | % (each side) |  |
| satin_column.py | Zig-zag Underlay | zigzag_underlay_max_stitch_length_mm | Maximum stitch length | mm |  |
| satin_column.py |  | random_seed | Random seed |  |  |
| stroke.py |  | satin_column | Running stitch along paths |  | (none) |
| stroke.py |  | stroke_method | Method |  | 0 |
| stroke.py |  | repeats | Repeats |  | 1 |
| stroke.py |  | bean_stitch_repeats | Bean stitch number of repeats |  | 0 |
| stroke.py |  | manual_pattern_placement | Manual stitch placement |  | False |
| stroke.py |  | running_stitch_length_mm | Running stitch length | mm | 2.5 |
| stroke.py |  | running_stitch_tolerance_mm | Stitch tolerance | mm | 0.2 |
| stroke.py |  | enable_random_stitch_length | Randomize stitch length |  | False |
| stroke.py |  | random_stitch_length_jitter_percent | Random stitch length jitter | ± % | 10 |
| stroke.py |  | max_stitch_length_mm | Max stitch length | mm | (none) |
| stroke.py |  | zigzag_spacing_mm | Zig-zag spacing (peak-to-peak) | mm | 0.4 |
| stroke.py |  | stroke_pull_compensation_mm | Pull compensation | mm (each side) | 0 |
| stroke.py |  | zigzag_angle | Zig-zag angle | ° | 0 |
| stroke.py |  | line_count | Number of lines |  | 10 |
| stroke.py |  | min_line_dist_mm | Minimum line distance | mm | (none) |
| stroke.py |  | satin_guide_pattern_position | Pattern position |  | default |
| stroke.py |  | staggers | Stagger lines this many times before repeating |  | 0 |
| stroke.py |  | skip_start | Skip first lines |  | 0 |
| stroke.py |  | skip_end | Skip last lines |  | 0 |
| stroke.py |  | flip_copies | Flip every second line |  | True |
| stroke.py |  | exponent | Line distance exponent |  | 1 |
| stroke.py |  | flip_exponent | Flip exponent |  | False |
| stroke.py |  | reverse | Reverse |  | False |
| stroke.py |  | reverse_rails | Reverse rails |  | automatic |
| stroke.py |  | swap_satin_rails | Swap rails |  | false |
| stroke.py |  | grid_size_mm | Grid size | mm | 0 |
| stroke.py |  | grid_first | Stitch grid first |  | False |
| stroke.py |  | scale_axis | Scale axis |  | 0 |
| stroke.py |  | scale_start | Starting scale | % | 100 |
| stroke.py |  | scale_end | Ending scale | % | 0.0 |
| stroke.py |  | rotate_ripples | Rotate |  | True |
| stroke.py |  | join_style | Join style |  | 0 |
| stroke.py |  | random_seed | Random seed |  |  |
