// Reads a time someone typed. A day is always built from its local calendar
// parts, so 8:00 stays 8:00 when the clocks change.

/** A moment ahead of now, or `past` when the words name one that has gone. `gone`: the moment that everyday words stood for. */
export type When = { at: number } | { gone: number } | 'past'

/** `isEither`: typed as `6:30`, which can be the morning or the evening. `is24`: typed the way a 24-hour clock shows it, as `06:30`. */
type Clock = { hour: number; minute: number; isEither?: boolean; is24?: boolean }
/** A day, as the date it falls on once a clock time is known. */
type Day = (clock: Clock, now: Date) => number | undefined

const WEEKDAYS = ['sunday', 'monday', 'tuesday', 'wednesday', 'thursday', 'friday', 'saturday']
const MONTHS = [
  'january', 'february', 'march', 'april', 'may', 'june',
  'july', 'august', 'september', 'october', 'november', 'december',
]

/** A moment as replies name it: `Friday, January 1 at 8:00 AM`. */
export const whenOf = (at: number) =>
  new Date(at).toLocaleString('en-US', { weekday: 'long', month: 'long', day: 'numeric', hour: 'numeric', minute: '2-digit' })

/** When a day with no hour starts. */
export const MORNING: Clock = { hour: 8, minute: 0 }
/** Before this hour, "overnight" means the night already under way. */
const NIGHT_ENDS = 5
const MINUTE = 60_000

/** Parts of a day: how many days on, the hour they mean, and the hours they run from and to. 25 is 1am on the next date. */
const PARTS = new Map([
  ['this afternoon', [0, 15, 12, 19]],
  ['tomorrow afternoon', [1, 15, 12, 19]],
  ['this evening', [0, 18, 17, 25]],
  ['tomorrow evening', [1, 18, 17, 25]],
  ['tonight', [0, 20, 17, 24 + NIGHT_ENDS]],
  ['tomorrow night', [1, 20, 17, 24 + NIGHT_ENDS]],
  ['end of day', [0, 17, 15, 24]],
  ['after lunch', [0, 13, 12, 19]],
  // By itself, it's in 3 hours.
  ['later today', [0, 0, 0, 24]],
] as const)
const ONES = [
  'one', 'two', 'three', 'four', 'five', 'six', 'seven', 'eight', 'nine', 'ten', 'eleven', 'twelve', 'thirteen',
  'fourteen', 'fifteen', 'sixteen', 'seventeen', 'eighteen', 'nineteen',
]
const TENS = ['twenty', 'thirty', 'forty', 'fifty', 'sixty', 'seventy', 'eighty', 'ninety']
const AMOUNTS = new Map([
  ['a', 1], ['an', 1], ['half an', 0.5], ['a couple', 2], ['a couple of', 2], ['a few', 3],
  ...ONES.map((word, i): [string, number] => [word, i + 1]),
  ...TENS.flatMap((ten, i) => ['', ...ONES.slice(0, 9)].map((one, j): [string, number] => [`${ten} ${one}`.trim(), (i + 2) * 10 + j])),
])

const local = (year: number, month: number, day: number, { hour, minute }: Clock) =>
  new Date(year, month, day, hour, minute).getTime()

const clockOf = (now: Date): Clock => ({ hour: now.getHours(), minute: now.getMinutes() })

const daysOn = (now: Date, days: number, clock: Clock) =>
  local(now.getFullYear(), now.getMonth(), now.getDate() + days, clock)

/** The date, or undefined for one that doesn't exist, such as February 30. */
function onDate(year: number, month: number, day: number, clock: Clock) {
  const at = local(year, month, day, clock)
  return new Date(at).getMonth() === month ? at : undefined
}

/** Where a full or shortened name stands in `names`: `fri`, `Friday`, `Sept`. */
const named = (names: string[], word: string) =>
  names.findIndex(name => name === word || (word.length >= 3 && name.startsWith(word)))

function readClock(text: string): Clock | undefined {
  if (/^(?:(?:in )?the )?morning$/.test(text)) return MORNING
  if (text === 'noon') return { hour: 12, minute: 0 }
  const m = /^(\d{1,2})(?::(\d{2}))?\s*([ap])\.?m\.?$/.exec(text) ?? /^(\d{1,2}):(\d{2})$/.exec(text)
  if (!m) return undefined
  const hour = Number(m[1])
  const minute = Number(m[2] ?? 0)
  if (minute > 59) return undefined
  if (!m[3]) return hour > 23 ? undefined : { hour, minute, isEither: hour > 0 && hour < 13, is24: m[1]!.startsWith('0') }
  if (hour < 1 || hour > 12) return undefined
  return { hour: (hour % 12) + (m[3] === 'p' ? 12 : 0), minute }
}

/** A clock time in the other half of the day. */
const otherHalf = (clock: Clock): Clock => ({ ...clock, hour: (clock.hour + 12) % 24 })

/** The next time a clock shows `clock`. `4:15` is whichever comes first, in the morning or the afternoon. */
function nextAt(clock: Clock, now: Date) {
  const clocks = clock.isEither && !clock.is24 ? [clock, otherHalf(clock)] : [clock]
  return Math.min(...clocks.flatMap(c => [0, 1].map(days => daysOn(now, days, c))).filter(at => at > now.getTime()))
}

/** A clock time on a day that was named. Nobody means the night with `tomorrow at 2:30`, so before 6 it's the afternoon. */
function onDay(day: Day, clock: Clock, now: Date) {
  if (!clock.isEither || clock.is24) return day(clock, now)
  const likely = { ...clock, hour: clock.hour % 12 < 6 ? (clock.hour % 12) + 12 : clock.hour }
  const at = day(likely, now)
  const other = day(otherHalf(likely), now)
  // `today at 9:30`, typed at noon, is tonight.
  return at !== undefined && at <= now.getTime() && other !== undefined && other > now.getTime() ? other : at
}

function readDay(text: string): Day | undefined {
  if (text === 'today') return (clock, now) => daysOn(now, 0, clock)
  if (text === 'tomorrow') return (clock, now) => daysOn(now, 1, clock)
  const weekday = named(WEEKDAYS, text)
  if (weekday >= 0) {
    return (clock, now) => {
      const days = (weekday - now.getDay() + 7) % 7
      const at = daysOn(now, days, clock)
      return at > now.getTime() ? at : daysOn(now, days + 7, clock)
    }
  }
  const iso = /^(\d{4})-(\d{1,2})-(\d{1,2})$/.exec(text)
  if (iso) return clock => onDate(Number(iso[1]), Number(iso[2]) - 1, Number(iso[3]), clock)
  const date = /^([a-z]+) (\d{1,2})$/.exec(text)
  const month = date ? named(MONTHS, date[1]!) : -1
  if (date && month >= 0) {
    // No year: the one that puts the date nearest to now. January 2 typed in
    // December is ahead; this morning's date is behind.
    return (clock, now) =>
      [-1, 0, 1]
        .map(years => onDate(now.getFullYear() + years, month, Number(date[2]), clock))
        .filter(at => at !== undefined)
        .sort((a, b) => Math.abs(a - now.getTime()) - Math.abs(b - now.getTime()))[0]
  }
  return undefined
}

function readSpan(text: string, now: Date): number | undefined {
  const m = /^(?:in|for) (?:(\d+) ?|an? )(m|mins?|minutes?|h|hrs?|hours?|d|days?)$/.exec(text)
  if (!m) return undefined
  const count = Number(m[1] ?? 1)
  if (m[2]!.startsWith('d')) return daysOn(now, count, clockOf(now))
  return now.getTime() + count * (m[2]!.startsWith('h') ? 60 : 1) * MINUTE
}

/** How many `text` says: `5`, `1.5`, `a`, `forty-five`. */
const amount = (text: string) => (/^\d+(?:\.\d+)?$/.test(text) ? Number(text) : AMOUNTS.get(text.replace('-', ' ')))

/** A day in everyday words, and the hour it means when none is typed. */
function readEverydayDay(text: string, now: Date): { day: Day; clock: Clock } | undefined {
  const part = PARTS.get(text as 'tonight')
  if (part) {
    const [days, hour, from, to] = part
    // Before 5am, `tonight` is the night already under way.
    const midnight = days === 0 && now.getHours() < NIGHT_ENDS ? 0 : 24
    const day: Day = ({ hour: typed, minute, isEither }) => {
      const inPart = [typed, ...(isEither ? [typed + 12] : []), typed + 24].find(at => at >= from && at < to)
      // `9am` is the morning whatever the part, but nobody means `9:30` in the afternoon.
      const at = inPart ?? (isEither ? undefined : typed)
      return at === undefined ? undefined : daysOn(now, days, { hour: at < 24 ? at : at - 24 + midnight, minute })
    }
    return { day, clock: { hour, minute: 0 } }
  }
  const weeks = amount(/^(?:(?:in|for|after) )?(.+) weeks?(?: from now)?$/.exec(text)?.[1] ?? '')
  if (weeks !== undefined)
    return Number.isInteger(weeks) ? { day: clock => daysOn(now, weeks * 7, clock), clock: clockOf(now) } : undefined

  const inMorning = (day: Day) => ({ day, clock: MORNING })
  // A week starts on Monday, so on a Monday the next one is 7 days on.
  const nextMonday = 7 - ((now.getDay() + 6) % 7)
  if (text === 'next week') return inMorning(clock => daysOn(now, nextMonday, clock))
  if (/^(?:this|the) weekend$/.test(text)) return inMorning(clock => daysOn(now, nextMonday - 2, clock))
  if (text === 'next month') return inMorning(clock => local(now.getFullYear(), now.getMonth() + 1, 1, clock))
  const weekday = named(WEEKDAYS, /^next ([a-z]+)$/.exec(text)?.[1] ?? '')
  if (weekday >= 0) return inMorning(clock => daysOn(now, nextMonday + ((weekday + 6) % 7), clock))

  const nth = /^the (\d{1,2})(?:st|nd|rd|th)$/.exec(text)
  if (nth) {
    // The next month that has this date. Today's counts too, even when its hour has gone.
    const inMonth = (months: number, clock: Clock) => {
      const first = new Date(now.getFullYear(), now.getMonth() + months, 1)
      return onDate(first.getFullYear(), first.getMonth(), Number(nth[1]), clock)
    }
    return inMorning(clock => [0, 1, 2].map(months => inMonth(months, clock)).find(at => at !== undefined && at >= daysOn(now, 0, { hour: 0, minute: 0 })))
  }
  const date = /^([a-z]+) (\d{1,2})(?:st|nd|rd|th)$/.exec(text) ?? /^(\d{1,2})\/(\d{1,2})$/.exec(text)
  const day = date && readDay(`${MONTHS[Number(date[1]) - 1] ?? date[1]} ${date[2]}`)
  return day ? inMorning(day) : undefined
}

// A single letter only counts after a number: `5m`, but not the `a m` of `8 a m`.
const DAYS = /^(.+?) ?(?:(?<=\d ?)d|days?)$/
const HOURS_AND_MINUTES = /^(?:(.+?) ?(?:(?<=\d ?)h|hrs?|hours?))?(?:(?:^|(?: and)? )(.+?) ?(?:(?<=\d ?)m|mins?|minutes?))?$/

/** The end of a length of time in everyday words: `an hour`, `after 5 minutes`, `5 minutes from now`. */
function readEverydaySpan(text: string, now: Date): number | undefined {
  const length = /^(?:(?:in|for|after) )?(.+?)(?: from now)?$/.exec(text)?.[1] ?? ''
  const days = amount(DAYS.exec(length)?.[1] ?? '')
  if (days !== undefined) return Number.isInteger(days) ? daysOn(now, days, clockOf(now)) : undefined
  const parts = length && HOURS_AND_MINUTES.exec(length)
  if (!parts) return undefined
  const [hours, minutes] = parts.slice(1).map(typed => (typed === undefined ? 0 : amount(typed)))
  return hours === undefined || minutes === undefined ? undefined : now.getTime() + Math.round((hours * 60 + minutes) * MINUTE)
}

/** The words of a time, in small letters, without an `until` or `on` in front. */
function wordsOf(text: string) {
  const words = text.toLowerCase().replace(/,/g, ' ').trim().split(/\s+/)
  if (words.length > 1 && /^(until|till|at|on)$/.test(words[0]!)) words.shift()
  return words
}

/** A day then a time, or a time then a day. */
function dayAndClock<T>(words: string[], read: (text: string) => T | undefined): { day: T; clock: Clock } | undefined {
  // Every time of day has one of these. Most words typed don't, and this is read for each few of them.
  if (!words.some(word => /\d|noon|morning/.test(word))) return undefined
  for (let i = 1; i < words.length; i++) {
    const left = words.slice(0, i).join(' ')
    const right = words.slice(i).join(' ').replace(/^(at|on) /, '')
    const clock = readClock(left) ?? readClock(right)
    const day = clock && (read(left) ?? read(right))
    // A date in numbers goes with a 24-hour clock.
    if (day) return { day, clock: { ...clock, is24: clock.is24 || words.some(word => /^\d{4}-/.test(word)) } }
  }
  return undefined
}

const isMoment = (at: number | undefined): at is number => at !== undefined && !Number.isNaN(new Date(at).getTime())

/** The moment `text` names in plain words, or undefined when it isn't a time at all. */
export function readPlainWhen(text: string, nowMs: number): When | undefined {
  const now = new Date(nowMs)
  const words = wordsOf(text)
  const whole = words.join(' ')
  if (!whole) return undefined

  const settle = (at: number | undefined): When | undefined => {
    if (!isMoment(at)) return undefined
    return at > nowMs ? { at } : 'past'
  }

  if (whole === 'overnight') return settle(daysOn(now, now.getHours() < NIGHT_ENDS ? 0 : 1, MORNING))
  const span = settle(readSpan(whole, now))
  if (span) return span

  const clock = readClock(whole)
  if (clock) return settle(nextAt(clock, now))
  const alone = readDay(whole)
  if (alone) return settle(alone(MORNING, now))
  const both = dayAndClock(words, readDay)
  return both && settle(onDay(both.day, both.clock, now))
}

/** The moment `text` names, in plain or everyday words. */
export function readWhen(text: string, nowMs: number): When | undefined {
  const plain = readPlainWhen(text, nowMs)
  if (plain) return plain
  const now = new Date(nowMs)
  const words = wordsOf(text)
  const whole = words.join(' ')
  const settle = (at: number | undefined): When | undefined => (isMoment(at) ? (at > nowMs ? { at } : { gone: at }) : undefined)

  if (/^(?:tonight at )?midnight(?: tonight)?$/.test(whole)) return settle(daysOn(now, 1, { hour: 0, minute: 0 }))
  if (whole === 'later today') {
    const at = nowMs + 3 * 60 * MINUTE
    return new Date(at).getDate() === now.getDate() ? { at } : { gone: at }
  }
  const span = readEverydaySpan(whole, now)
  if (span !== undefined) return settle(span)
  const alone = readEverydayDay(whole, now)
  if (alone) return settle(alone.day(alone.clock, now))
  // An hour after `a week from now` isn't read, just as after `3 days from now`.
  const both = dayAndClock(words, day => (day.endsWith(' from now') ? undefined : readEverydayDay(day, now)?.day))
  return both && settle(onDay(both.day, both.clock, now))
}
