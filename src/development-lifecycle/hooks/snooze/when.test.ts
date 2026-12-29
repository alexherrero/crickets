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
  const d = new Date('at' in when ? when.at : when.gone)
  const two = (n: number) => String(n).padStart(2, '0')
  return `${'at' in when ? '' : 'gone '}${d.getFullYear()}-${two(d.getMonth() + 1)}-${two(d.getDate())} ${two(d.getHours())}:${two(d.getMinutes())}`
}
/** Each line: what was typed, when (a Wednesday unless it says so), what it means. */
const cases = (name: string, rows: [string, string, string | undefined][]) =>
  test(name, () => {
    for (const [typed, now, want] of rows) {
      expect(`${typed} at ${now}: ${reads(typed, now)}`).toBe(`${typed} at ${now}: ${want}`)
    }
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
cases('everyday times', [
  ['this afternoon', '2026-12-23 09:00', '2026-12-23 15:00'],
  ['tomorrow afternoon', '2026-12-23 09:00', '2026-12-24 15:00'],
  ['this evening', '2026-12-23 09:00', '2026-12-23 18:00'],
  ['tomorrow evening', '2026-12-23 09:00', '2026-12-24 18:00'],
  ['tonight', '2026-12-23 09:00', '2026-12-23 20:00'],
  ['tomorrow night', '2026-12-23 09:00', '2026-12-24 20:00'],
  ['end of day', '2026-12-23 09:00', '2026-12-23 17:00'],
  ['after lunch', '2026-12-23 09:00', '2026-12-23 13:00'],
  ['midnight', '2026-12-23 09:00', '2026-12-24 00:00'],
  ['later today', '2026-12-23 09:00', '2026-12-23 12:00'],
  ['5 minutes', '2026-12-23 09:00', '2026-12-23 09:05'],
  ['an hour', '2026-12-23 09:00', '2026-12-23 10:00'],
  ['after 5 minutes', '2026-12-23 09:00', '2026-12-23 09:05'],
  ['5 minutes from now', '2026-12-23 09:00', '2026-12-23 09:05'],
  ['in five minutes', '2026-12-23 09:00', '2026-12-23 09:05'],
  ['in a few minutes', '2026-12-23 09:00', '2026-12-23 09:03'],
  ['in half an hour', '2026-12-23 09:00', '2026-12-23 09:30'],
  ['in 1.5 hours', '2026-12-23 09:00', '2026-12-23 10:30'],
  ['in 1 hour and 30 minutes', '2026-12-23 09:00', '2026-12-23 10:30'],
  ['in a couple of hours', '2026-12-23 09:00', '2026-12-23 11:00'],
  ['in a week', '2026-12-23 09:00', '2026-12-30 09:00'],
  ['in 2 weeks', '2026-12-23 09:00', '2027-01-06 09:00'],
  ['next week', '2026-12-23 09:00', '2026-12-28 08:00'],
  ['next Monday', '2026-12-23 09:00', '2026-12-28 08:00'],
  ['next Wednesday', '2026-12-23 09:00', '2026-12-30 08:00'],
  ['next Sunday', '2026-12-23 09:00', '2027-01-03 08:00'],
  ['this weekend', '2026-12-23 09:00', '2026-12-26 08:00'],
  ['the weekend', '2026-12-23 09:00', '2026-12-26 08:00'],
  ['next month', '2026-12-23 09:00', '2027-01-01 08:00'],
  ['January 5th', '2026-12-23 09:00', '2027-01-05 08:00'],
  ['1/5', '2026-12-23 09:00', '2027-01-05 08:00'],
  ['the 5th', '2026-12-23 09:00', '2027-01-05 08:00'],
])
cases('other ways to say a length of time', [
  ['forty-five minutes', '2026-12-23 09:00', '2026-12-23 09:45'],
  ['twenty five minutes', '2026-12-23 09:00', '2026-12-23 09:25'],
  ['90m', '2026-12-23 09:00', '2026-12-23 10:30'],
  ['2h 15m', '2026-12-23 09:00', '2026-12-23 11:15'],
  ['an hour 30 minutes', '2026-12-23 09:00', '2026-12-23 10:30'],
  ['a couple hours', '2026-12-23 09:00', '2026-12-23 11:00'],
  ['three days', '2026-12-23 09:00', '2026-12-26 09:00'],
  ['a week from now', '2026-12-23 09:00', '2026-12-30 09:00'],
])
cases('an hour that is typed wins', [
  ['tonight at 9pm', '2026-12-23 09:00', '2026-12-23 21:00'],
  ['9pm tonight', '2026-12-23 09:00', '2026-12-23 21:00'],
  ['next Friday at 9am', '2026-12-23 09:00', '2027-01-01 09:00'],
  ['noon on the 5th', '2026-12-23 09:00', '2027-01-05 12:00'],
  ['later today at 3pm', '2026-12-23 09:00', '2026-12-23 15:00'],
  ['in 2 weeks at 8am', '2026-12-23 09:00', '2027-01-06 08:00'],
  ['this weekend, 10am', '2026-12-23 09:00', '2026-12-26 10:00'],
  ['tonight at 1am', '2026-12-23 09:00', '2026-12-24 01:00'],
  ['tomorrow night at 1am', '2026-12-23 09:00', '2026-12-25 01:00'],
  ['tonight at 1am', '2026-12-23 00:30', '2026-12-23 01:00'],
  ['tomorrow night at 1am', '2026-12-23 00:30', '2026-12-25 01:00'],
  ['tonight at midnight', '2026-12-23 09:00', '2026-12-24 00:00'],
])
cases('an hour with no am or pm is the one in that part of the day', [
  ['tomorrow evening at 6:30', '2026-12-23 09:00', '2026-12-24 18:30'],
  ['6:30 tomorrow evening', '2026-12-23 09:00', '2026-12-24 18:30'],
  ['this evening at 11:00', '2026-12-23 09:00', '2026-12-23 23:00'],
  ['this evening at 12:00', '2026-12-23 09:00', '2026-12-24 00:00'],
  ['this evening at 12:30am', '2026-12-23 09:00', '2026-12-24 00:30'],
  ['this evening at 5:00', '2026-12-23 09:00', '2026-12-23 17:00'],
  ['this evening at 1:00', '2026-12-23 09:00', undefined],
  ['this evening at 4:59', '2026-12-23 09:00', undefined],
  ['tomorrow afternoon at 3:30', '2026-12-23 09:00', '2026-12-24 15:30'],
  ['tomorrow afternoon at 12:30', '2026-12-23 09:00', '2026-12-24 12:30'],
  ['this afternoon at 6:59', '2026-12-23 09:00', '2026-12-23 18:59'],
  ['this afternoon at 7:00', '2026-12-23 09:00', undefined],
  ['tomorrow afternoon at 9:30', '2026-12-23 09:00', undefined],
  ['tonight at 9:30', '2026-12-23 09:00', '2026-12-23 21:30'],
  ['tonight at 5:00', '2026-12-23 09:00', '2026-12-23 17:00'],
  ['tonight at 4:59', '2026-12-23 09:00', '2026-12-24 04:59'],
  ['tonight at 12:00', '2026-12-23 09:00', '2026-12-24 00:00'],
  ['tomorrow night at 1:30', '2026-12-23 09:00', '2026-12-25 01:30'],
  ['tonight at 1:30', '2026-12-23 00:30', '2026-12-23 01:30'],
  ['tomorrow night at 1:30', '2026-12-23 00:30', '2026-12-25 01:30'],
  ['tonight at 9:30', '2026-12-23 00:30', '2026-12-23 21:30'],
  ['tonight at 1:30', '2026-12-23 05:00', '2026-12-24 01:30'],
  ['tonight at 0:30', '2026-12-23 09:00', '2026-12-24 00:30'],
  ['after lunch at 1:30', '2026-12-23 09:00', '2026-12-23 13:30'],
  ['end of day at 5:30', '2026-12-23 09:00', '2026-12-23 17:30'],
  ['end of day at 2:30', '2026-12-23 09:00', undefined],
  ['this evening at 6:30', '2026-12-23 19:00', 'gone 2026-12-23 18:30'],
  // As typed: the 24-hour clock, am or pm, or a day with no part.
  ['tonight at 21:30', '2026-12-23 09:00', '2026-12-23 21:30'],
  ['this evening at 13:00', '2026-12-23 09:00', '2026-12-23 13:00'],
  ['tomorrow afternoon at 0:30', '2026-12-23 09:00', '2026-12-24 00:30'],
  ['tomorrow evening at 9am', '2026-12-23 09:00', '2026-12-24 09:00'],
  ['later today at 10:30', '2026-12-23 09:00', '2026-12-23 10:30'],
  ['next Friday at 6:30', '2026-12-23 09:00', '2027-01-01 06:30'],
  ['tomorrow at 6:30', '2026-12-23 09:00', '2026-12-24 06:30'],
  ['tomorrow night at 1:30', '2026-03-07 09:00', '2026-03-09 01:30'],
  ['tonight at 1:30', '2026-03-07 09:00', '2026-03-08 01:30'],
])
cases('an everyday time that has gone says which', [
  ['this afternoon', '2026-12-23 15:00', 'gone 2026-12-23 15:00'],
  ['tonight', '2026-12-23 21:00', 'gone 2026-12-23 20:00'],
  ['tonight at 9pm', '2026-12-23 22:00', 'gone 2026-12-23 21:00'],
  ['end of day', '2026-12-23 17:30', 'gone 2026-12-23 17:00'],
  ['later today', '2026-12-23 20:59', '2026-12-23 23:59'],
  ['later today', '2026-12-23 21:00', 'gone 2026-12-24 00:00'],
  ['the weekend', '2026-12-27 09:00', 'gone 2026-12-26 08:00'],
  ['the 23rd', '2026-12-23 09:00', 'gone 2026-12-23 08:00'],
  ['0 minutes', '2026-12-23 09:00', 'gone 2026-12-23 09:00'],
  ['later today at 1am', '2026-12-23 09:00', 'gone 2026-12-23 01:00'],
])
cases('everyday times over the end of a week, a month and a year', [
  ['next week', '2026-12-27 09:00', '2026-12-28 08:00'],
  ['next Monday', '2026-12-28 07:00', '2027-01-04 08:00'],
  ['next Sunday', '2026-12-27 09:00', '2027-01-03 08:00'],
  ['this weekend', '2026-12-26 07:00', '2026-12-26 08:00'],
  ['tomorrow night', '2026-12-31 09:00', '2027-01-01 20:00'],
  ['midnight', '2026-12-31 09:00', '2027-01-01 00:00'],
  ['next month', '2026-01-31 09:00', '2026-02-01 08:00'],
  ['the 31st', '2026-02-10 09:00', '2026-03-31 08:00'],
  ['the 30th', '2026-01-31 09:00', '2026-03-30 08:00'],
  ['the 5th', '2026-01-31 09:00', '2026-02-05 08:00'],
  ['in a week', '2026-02-25 09:00', '2026-03-04 09:00'],
  ['the 29th', '2028-02-10 09:00', '2028-02-29 08:00'],
])
cases('everyday times when the clocks change', [
  ['in a week', '2026-03-04 09:00', '2026-03-11 09:00'],
  ['in a week', '2026-10-28 09:00', '2026-11-04 09:00'],
  ['next week', '2026-03-04 09:00', '2026-03-09 08:00'],
  ['next week', '2026-10-28 09:00', '2026-11-02 08:00'],
  ['tomorrow night', '2026-03-07 09:00', '2026-03-08 20:00'],
  ['tomorrow evening', '2026-10-31 09:00', '2026-11-01 18:00'],
  ['three days', '2026-10-30 09:00', '2026-11-02 09:00'],
])
cases('not an everyday time', [
  ['the 32nd', '2026-12-23 09:00', undefined],
  ['the 0th', '2026-12-23 09:00', undefined],
  ['13/5', '2026-12-23 09:00', undefined],
  ['2/30', '2026-12-23 09:00', undefined],
  ['February 30th', '2026-12-23 09:00', undefined],
  ['January', '2026-12-23 09:00', undefined],
  ['next', '2026-12-23 09:00', undefined],
  ['next weekend', '2026-12-23 09:00', undefined],
  ['next time', '2026-12-23 09:00', undefined],
  ['next mo', '2026-12-23 09:00', undefined],
  ['a week from now at 9:30', '2026-12-23 09:00', undefined],
  ['a', '2026-12-23 09:00', undefined],
  ['in', '2026-12-23 09:00', undefined],
  ['in a', '2026-12-23 09:00', undefined],
  ['minutes', '2026-12-23 09:00', undefined],
  ['and 5 minutes', '2026-12-23 09:00', undefined],
  ['1.5 weeks', '2026-12-23 09:00', undefined],
  ['1.5 days', '2026-12-23 09:00', undefined],
  ['an hour and a half', '2026-12-23 09:00', undefined],
  ['1,5 hours', '2026-12-23 09:00', undefined],
  ['half', '2026-12-23 09:00', undefined],
  ['a few', '2026-12-23 09:00', undefined],
  ['a m', '2026-12-23 09:00', undefined],
  ['this', '2026-12-23 09:00', undefined],
  ['weekend', '2026-12-23 09:00', undefined],
  ['the day', '2026-12-23 09:00', undefined],
  ['week', '2026-12-23 09:00', undefined],
  ['constructor', '2026-12-23 09:00', undefined],
  ['tomorrow midnight', '2026-12-23 09:00', undefined],
  ['tonight tomorrow', '2026-12-23 09:00', undefined],
])
test('an everyday length of time is as long when the clocks change', () => {
  for (const night of ['2026-03-08', '2026-11-01', '2026-03-29', '2026-10-25']) {
    const now = at(`${night} 00:30`)
    expect(readWhen('2 hours and 30 minutes', now)).toEqual({ at: now + 2.5 * 3_600_000 })
  }
})
