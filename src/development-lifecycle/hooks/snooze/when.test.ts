import { expect, test } from 'claude-code/testing'

import { readWhen } from './when'

// These hold in any time zone. The test tool uses the computer's own and ignores
// TZ, so CI sets the machine to Los Angeles, where the clocks went forward on
// 2026-03-08 and back on 2026-11-01, at 2:00.
const at = (text: string) => {
  const [date, time] = text.split(' ')
  const [y, mo, d] = date!.split('-').map(Number)
  const [h, mi] = time!.split(':').map(Number)
  return new Date(y!, mo! - 1, d, h, mi).getTime()
}
const reads = (typed: string, now: string) => {
  const when = readWhen(typed, at(now))
  if (when === undefined || when === 'past') return when
  const d = new Date(when.at)
  const two = (n: number) => String(n).padStart(2, '0')
  return `${d.getFullYear()}-${two(d.getMonth() + 1)}-${two(d.getDate())} ${two(d.getHours())}:${two(d.getMinutes())}`
}
/** Each line: what was typed, when (a Wednesday unless it says so), what it means. */
const cases = (name: string, rows: [string, string, string | undefined][]) =>
  test(name, () => {
    for (const [typed, now, want] of rows) {
      expect(`${typed} at ${now}: ${reads(typed, now)}`).toBe(`${typed} at ${now}: ${want}`)
    }
  })

test('these tests run in the time zone they were written for', () => {
  expect(new Date(at('2026-12-23 12:00')).getTimezoneOffset()).toBe(480)
})

cases('overnight, before and after midnight', [
  ['overnight', '2026-12-23 22:00', '2026-12-24 08:00'],
  ['overnight', '2026-12-24 00:30', '2026-12-24 08:00'],
  ['overnight', '2026-12-24 04:59', '2026-12-24 08:00'],
  ['overnight', '2026-12-24 05:00', '2026-12-25 08:00'],
])
cases('a clock time is the next one ahead', [
  ['until 8am', '2026-12-23 09:00', '2026-12-24 08:00'],
  ['until 8am', '2026-12-23 07:00', '2026-12-23 08:00'],
  ['8am', '2026-12-23 08:00', '2026-12-24 08:00'],
  ['at 8:30 PM', '2026-12-23 09:00', '2026-12-23 20:30'],
  ['20:30', '2026-12-23 09:00', '2026-12-23 20:30'],
  ['till 9 a.m.', '2026-12-23 08:00', '2026-12-23 09:00'],
  ['12am', '2026-12-23 09:00', '2026-12-24 00:00'],
  ['12pm', '2026-12-23 09:00', '2026-12-23 12:00'],
  ['noon', '2026-12-23 13:00', '2026-12-24 12:00'],
])
cases('a day, with or without a time', [
  ['Friday', '2026-12-23 09:00', '2026-12-25 08:00'],
  ['on fri', '2026-12-25 07:00', '2026-12-25 08:00'],
  ['thurs', '2026-12-23 09:00', '2026-12-24 08:00'],
  ['Sept 4', '2026-08-23 09:00', '2026-09-04 08:00'],
  ['Friday', '2026-12-25 09:00', '2027-01-01 08:00'],
  ['until Monday 9am', '2026-12-23 09:00', '2026-12-28 09:00'],
  ['9am on Monday', '2026-12-23 09:00', '2026-12-28 09:00'],
  ['tomorrow', '2026-12-23 09:00', '2026-12-24 08:00'],
  ['tomorrow morning', '2026-12-23 09:00', '2026-12-24 08:00'],
  ['tomorrow at 3pm', '2026-12-23 09:00', '2026-12-24 15:00'],
  ['2026-12-26', '2026-12-23 09:00', '2026-12-26 08:00'],
  ['Dec 26, 9:15am', '2026-12-23 09:00', '2026-12-26 09:15'],
  ['December 26 at noon', '2026-12-23 09:00', '2026-12-26 12:00'],
])
cases('a date with no year is the nearest one', [
  ['Jan 2', '2026-12-23 09:00', '2027-01-02 08:00'],
  ['Dec 23 8am', '2026-12-23 09:00', 'past'],
  ['Dec 30', '2027-01-02 09:00', 'past'],
])
cases('a length of time', [
  ['in 3 hours', '2026-12-23 09:20', '2026-12-23 12:20'],
  ['for 90 minutes', '2026-12-23 09:20', '2026-12-23 10:50'],
  ['in an hour', '2026-12-23 09:20', '2026-12-23 10:20'],
  ['in a day', '2026-12-23 09:20', '2026-12-24 09:20'],
  ['in 30m', '2026-12-23 09:20', '2026-12-23 09:50'],
  ['for 3h', '2026-12-23 09:20', '2026-12-23 12:20'],
  ['in 2 days', '2026-12-23 09:20', '2026-12-25 09:20'],
])
cases('a time that has gone', [
  ['today 8am', '2026-12-23 09:00', 'past'],
  ['today at 8am', '2026-12-23 09:00', 'past'],
  ['2026-12-01 9am', '2026-12-23 09:00', 'past'],
  ['in 0 minutes', '2026-12-23 09:00', 'past'],
  ['in 00 hours', '2026-12-23 09:00', 'past'],
])
cases('when the clocks change', [
  ['overnight', '2026-03-07 22:00', '2026-03-08 08:00'],
  ['overnight', '2026-10-31 22:00', '2026-11-01 08:00'],
  ['in 1 day', '2026-03-07 09:00', '2026-03-08 09:00'],
  ['in 1 day', '2026-10-31 09:00', '2026-11-01 09:00'],
])
test('3 hours are 3 hours, also when the clocks change', () => {
  // The night of the change in the United States, and in Europe.
  for (const night of ['2026-03-08', '2026-11-01', '2026-03-29', '2026-10-25']) {
    const now = at(`${night} 00:30`)
    expect(readWhen('in 3 hours', now)).toEqual({ at: now + 3 * 3_600_000 })
  }
})
cases('not a time', [
  ['', '2026-12-23 09:00', undefined],
  ['until', '2026-12-23 09:00', undefined],
  ['in and', '2026-12-23 09:00', undefined],
  ['in am', '2026-12-23 09:00', undefined],
  ['until 8', '2026-12-23 09:00', undefined],
  ['235', '2026-12-23 09:00', undefined],
  ['13pm', '2026-12-23 09:00', undefined],
  ['0am', '2026-12-23 09:00', undefined],
  ['25:00', '2026-12-23 09:00', undefined],
  ['8:75am', '2026-12-23 09:00', undefined],
  ['Feb 30', '2026-12-23 09:00', undefined],
  ['2026-13-01', '2026-12-23 09:00', undefined],
  ['in 99999999999999 days', '2026-12-23 09:00', undefined],
  ['today tomorrow', '2026-12-23 09:00', undefined],
  ['235 8am', '2026-12-23 09:00', undefined],
])
