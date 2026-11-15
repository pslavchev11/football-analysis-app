/**
 * StatsBomb position names to the short labels coaches use. There are about 25 names; anything not
 * in the map falls back to its initials ("Left Inverted Wing Back" -> "LIWB").
 */
const ABBREVIATIONS: Record<string, string> = {
  Goalkeeper: 'GK',
  'Right Back': 'RB',
  'Right Center Back': 'RCB',
  'Center Back': 'CB',
  'Left Center Back': 'LCB',
  'Left Back': 'LB',
  'Right Wing Back': 'RWB',
  'Left Wing Back': 'LWB',
  'Right Defensive Midfield': 'RDM',
  'Center Defensive Midfield': 'CDM',
  'Left Defensive Midfield': 'LDM',
  'Right Midfield': 'RM',
  'Right Center Midfield': 'RCM',
  'Center Midfield': 'CM',
  'Left Center Midfield': 'LCM',
  'Left Midfield': 'LM',
  'Right Wing': 'RW',
  'Right Attacking Midfield': 'RAM',
  'Center Attacking Midfield': 'CAM',
  'Left Attacking Midfield': 'LAM',
  'Left Wing': 'LW',
  'Right Center Forward': 'RCF',
  Striker: 'ST',
  'Center Forward': 'CF',
  'Left Center Forward': 'LCF',
  'Secondary Striker': 'SS',
}

export function positionAbbr(position: string): string {
  return (
    ABBREVIATIONS[position] ??
    position
      .split(/\s+/)
      .filter(Boolean)
      .map((w) => w[0])
      .join('')
      .toUpperCase()
  )
}
