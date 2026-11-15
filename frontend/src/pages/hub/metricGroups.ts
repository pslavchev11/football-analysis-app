/** Which catalogue metrics each hub section lists, in reading order. */
export const METRIC_GROUPS = {
  attack: ['npxg_p90', 'shots_p90', 'npxg_per_shot', 'crosses_p90', 'sp_xg_p90'],
  defence: ['npxga_p90', 'sp_xga_p90'],
  pressing: ['ppda', 'high_regains_p90', 'pressures_p90', 'pressure_f3_share'],
  buildUp: [
    'pass_share',
    'pass_completion',
    'forward_pass_pct',
    'goal_kick_long_pct',
    'field_tilt',
    'entries_left_pct',
    'entries_centre_pct',
    'entries_right_pct',
  ],
  chances: ['npxg_p90', 'shots_p90', 'npxg_per_shot', 'npxga_p90', 'crosses_p90'],
  setPieces: ['sp_xg_p90', 'sp_xga_p90'],
} as const
