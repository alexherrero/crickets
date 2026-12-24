// Reads a time someone typed. A day is always built from its local calendar
// parts, so 8:00 stays 8:00 when the clocks change.

/** A moment ahead of now, or `past` when the words name one that has gone. */
export type When = { at: number } | 'past'

type Clock = { hour: number; minute: number }
/** A day, as the date it falls on once a clock time is known. */
type Day = (clock: Clock, now: Date) => number | undefined

const WEEKDAYS = ['sunday', 'monday', 'tuesday', 'wednesday', 'thursday', 'friday', 'saturday']
const MONTHS = [
  'january', 'february', 'march', 'april', 'may', 'june',
  'july', 'august', 'september', 'october', 'november', 'december',
]
const MORNING: Clock = { hour: 8, minute: 0 }
/** Before this hour, "overnight" means the night already under way. */
const NIGHT_ENDS = 5
const MINUTE = 60_000

const local = (year: number, month: number, day: number, { hour, minute }: Clock) =>
  new Date(year, month, day, hour, minute).getTime()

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
  if (!m[3]) return hour > 23 ? undefined : { hour, minute }
  if (hour < 1 || hour > 12) return undefined
  return { hour: (hour % 12) + (m[3] === 'p' ? 12 : 0), minute }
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
  if (m[2]!.startsWith('d')) return daysOn(now, count, { hour: now.getHours(), minute: now.getMinutes() })
  return now.getTime() + count * (m[2]!.startsWith('h') ? 60 : 1) * MINUTE
}

/** The moment `text` names, or undefined when it isn't a time at all. */
export function readWhen(text: string, nowMs: number): When | undefined {
  const now = new Date(nowMs)
  const words = text.toLowerCase().replace(/,/g, ' ').trim().split(/\s+/)
  // Not `on overnight` or `at in 2 hours`: there the first word ends a note.
  const lead = /^(?:overnight|today|tomorrow|in|for)$/.test(words[1] ?? '') ? /^(?:until|till)$/ : /^(?:until|till|at|on)$/
  if (words.length > 1 && lead.test(words[0]!)) words.shift()
  const whole = words.join(' ')
  if (!whole) return undefined

  const settle = (at: number | undefined): When | undefined => {
    if (at === undefined || Number.isNaN(new Date(at).getTime())) return undefined
    return at > nowMs ? { at } : 'past'
  }

  if (whole === 'overnight') return settle(daysOn(now, now.getHours() < NIGHT_ENDS ? 0 : 1, MORNING))
  const span = settle(readSpan(whole, now))
  if (span) return span

  const clock = readClock(whole)
  if (clock) {
    const today = daysOn(now, 0, clock)
    return settle(today > nowMs ? today : daysOn(now, 1, clock))
  }
  // A day by itself, a day then a time, or a time then a day.
  const alone = readDay(whole)
  if (alone) return settle(alone(MORNING, now))
  for (let i = 1; i < words.length; i++) {
    const left = words.slice(0, i).join(' ')
    const right = words.slice(i).join(' ').replace(/^(at|on) /, '')
    const day = readDay(left) ?? readDay(right)
    const time = readClock(left) ?? readClock(right)
    if (day && time) return settle(day(time, now))
  }
  return undefined
}
