import { useState } from 'react'

export type PhotoData = {
  src: string
  width: number
  height: number
  about: string
  where: { city?: string; state?: string; country?: string }
  page: string
  credit: string
  license: string
}

const LABELS = { city: 'City', state: 'State', country: 'Country' } as const

const isPhotoAddress = (src: string) => /^https:\/\/[a-z.]+\.wikimedia\.org\//.test(src)

/** City, state and country, each with its label. */
export function Where({ where }: { where: PhotoData['where'] }) {
  const known = (['city', 'state', 'country'] as const).filter((part) => where[part])
  if (known.length === 0) return null
  return (
    <dl className="where">
      {known.map((part) => (
        <div key={part}><dt>{LABELS[part]}</dt><dd>{where[part]}</dd></div>
      ))}
    </dl>
  )
}

export function Credit({ data }: { data: PhotoData }) {
  const by = [data.credit, data.license].filter(Boolean).join(', ')
  return (
    <p className="credit">
      Photo: {by || 'see source'}, from{' '}
      {data.page.startsWith('https://en.wikipedia.org/')
        ? <a href={data.page} target="_blank" rel="noopener noreferrer">Wikipedia</a>
        : 'Wikipedia'}
    </p>
  )
}

export function Photo({ data, title }: { data: PhotoData; title: string }) {
  const [missing, setMissing] = useState(false)
  if (missing || !isPhotoAddress(data.src)) return <p>The photo could not be loaded. Check the internet.</p>
  return (
    <img
      className="photo" src={data.src} alt={title} width={data.width} height={data.height}
      referrerPolicy="no-referrer" onError={() => setMissing(true)}
    />
  )
}

/** In the chat. Voice mode shows the same parts as a full page. */
export default function PhotoCard({ data, title }: { data: PhotoData; title: string }) {
  return (
    <>
      <Photo data={data} title={title} />
      {data.about && <p className="about">{data.about}</p>}
      <Where where={data.where} />
      <Credit data={data} />
    </>
  )
}
