export type Venue = 'home' | 'away'
export type Sample = { n?: number; venue?: Venue }

/** Reads the sample from the query string. Invalid values are dropped, never thrown. */
export function readSample(params: URLSearchParams | string): Sample {
  const search = typeof params === 'string' ? new URLSearchParams(params) : params
  const sample: Sample = {}
  const n = search.get('n')
  if (n && /^\d+$/.test(n) && Number(n) >= 1) sample.n = Number(n)
  const venue = search.get('venue')
  if (venue === 'home' || venue === 'away') sample.venue = venue
  return sample
}

/** The API's `last_n` and `venue` parameters; absent keys mean "all". */
export function sampleToApi(sample: Sample): { last_n?: number; venue?: Venue } {
  const out: { last_n?: number; venue?: Venue } = {}
  if (sample.n != null) out.last_n = sample.n
  if (sample.venue) out.venue = sample.venue
  return out
}

/** Writes the sample into a copy of `params`, removing keys that are unset. */
export function writeSample(params: URLSearchParams, sample: Sample): URLSearchParams {
  const next = new URLSearchParams(params)
  if (sample.n != null) next.set('n', String(sample.n))
  else next.delete('n')
  if (sample.venue) next.set('venue', sample.venue)
  else next.delete('venue')
  return next
}
