import Card from '../../cards/Card'
import { Credit, Photo, Where, type PhotoData } from '../../cards/PhotoCard'
import type { SourcesData } from '../../cards/SourcesCard'
import type { Artifact } from '../../lib/api'
import { tidyNumbers } from '../../lib/text'

const MEDIA = ['photo', 'map', 'chart', 'image']
const SHORT = 90 // an answer up to this length is shown in large letters

type Source = SourcesData['sources'][number]

const host = (url: string) => new URL(url).hostname.replace(/^www\./, '')

/** The numbers in an answer, such as [2], become links to the website. */
function withLinks(text: string, sources: Source[]) {
  return tidyNumbers(text).replace(/\*\*?/g, '').split(/\s?\[(\d+)\]/g).map((part, i) => {
    if (i % 2 === 0) return part
    const source = sources.find((one) => one.number === Number(part))
    return source && (
      <sup key={i}>
        <a href={source.url} target="_blank" rel="noopener noreferrer" aria-label={`Source: ${host(source.url)}`}>{part}</a>
      </sup>
    )
  })
}

const isRow = (line: string) => line.trim().startsWith('|')
const cells = (line: string) => line.trim().replace(/^\||\|$/g, '').split('|').map((cell) => cell.trim())

/** Websites and AI models like lists and tables. This shows them as such, and not their signs. */
function Answer({ text, sources, large }: { text: string; sources: Source[]; large: boolean }) {
  const blocks: string[][] = []
  for (const line of text.split('\n').filter((one) => one.trim())) {
    const kind = (one: string) => (isRow(one) ? 'row' : /^\s*[-•*] /.test(one) ? 'item' : 'text')
    const last = blocks.at(-1)
    if (last && kind(line) !== 'text' && kind(last[0]) === kind(line)) last.push(line)
    else blocks.push([line])
  }
  return blocks.map((lines, i) => {
    if (isRow(lines[0])) {
      const [head, ...rows] = lines.filter((line) => !/^[\s|:-]+$/.test(line)).map(cells)
      return (
        <div key={i} className="table">
          <table>
            <thead><tr>{head?.map((cell, c) => <th key={c}>{withLinks(cell, sources)}</th>)}</tr></thead>
            <tbody>
              {rows.map((row, r) => <tr key={r}>{row.map((cell, c) => <td key={c}>{withLinks(cell, sources)}</td>)}</tr>)}
            </tbody>
          </table>
        </div>
      )
    }
    if (/^\s*[-•*] /.test(lines[0])) {
      return (
        <ul key={i} className="answer">
          {lines.map((line, l) => <li key={l}>{withLinks(line.replace(/^\s*[-•*] /, ''), sources)}</li>)}
        </ul>
      )
    }
    return <p key={i} className={large ? 'answer large' : 'answer'}>{withLinks(lines[0].replace(/^#+ /, ''), sources)}</p>
  })
}

type Props = { question: string; answer: string; cards: Artifact[] }

/** What A1 found, like a page of search results that is already read and summed up. */
export default function Result({ question, answer, cards }: Props) {
  const media = cards.findLast((card) => MEDIA.includes(card.type))
  const photo = media?.type === 'photo' ? (media.data as PhotoData) : null
  const search = cards.findLast((card) => card.type === 'sources')?.data as
    (SourcesData & { answer?: string }) | undefined
  const sources = (search?.sources ?? []).filter((source) => /^https?:\/\//.test(source.url))
  const others = cards.filter((card) => card !== media && !MEDIA.includes(card.type) && card.type !== 'sources')
  // A1 says the short version. The screen has room for the longer one.
  const text = search?.answer || answer

  return (
    <article className={`result ${media ? 'with-media' : ''}`} aria-label="Result">
      {media && (
        <div className="result-media">
          {photo ? <Photo data={photo} title={media.title} /> : <Card card={media} />}
        </div>
      )}
      <div className="result-text">
        <p className="question">{question}</p>
        {photo && <h1>{media?.title}</h1>}
        {text
          ? <Answer text={text} sources={sources} large={text.length <= SHORT && !photo} />
          : photo?.about && <p className="answer">{photo.about}</p>}
        {photo && <Where where={photo.where} />}
        {others.map((card) => <Card key={card.id} card={card} />)}
        {sources.length > 0 && (
          <section aria-label="Websites">
            <h2>From these websites</h2>
            <ol className="websites">
              {sources.map((source) => (
                <li key={source.number}>
                  <a href={source.url} target="_blank" rel="noopener noreferrer">
                    <strong>{host(source.url)}</strong>
                    <span>{source.title}</span>
                  </a>
                </li>
              ))}
            </ol>
          </section>
        )}
        {photo && <Credit data={photo} />}
      </div>
    </article>
  )
}
