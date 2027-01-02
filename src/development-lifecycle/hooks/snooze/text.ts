// The app draws a reply as a chat message, where a title or a note could turn
// into a link or bold text. In code marks it stays as it was typed.
const plain = (text: string) => text.replaceAll('`', "'")
export const code = (text: string) => `\`${plain(text).replace(/\s+/g, ' ')}\``
export const block = (text: string) => ['```', plain(text), '```'].join('\n')

/** What `text` says, a sentence at a time. Whatever is in code marks or quotes ends none. */
export const sentences = (text: string) => (text.match(/(?:`[^`]*`|"[^"]*"|[^])+?(?:[.?!](?=\s|$)|$)/g) ?? [text]).map(s => s.trim()).filter(Boolean)

export const words = (error: unknown) => String((error as Error)?.message ?? error)
