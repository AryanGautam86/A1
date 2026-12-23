import { useState } from 'react'

export type ImageData = { image: string; alt: string; url: string | null }

export default function ImageCard({ data }: { data: ImageData }) {
  const [missing, setMissing] = useState(false)
  return (
    <>
      {missing ? (
        <p>This picture is no longer on this computer.</p>
      ) : (
        <img
          className="picture"
          src={`/api/connections/figma/images/${encodeURIComponent(data.image)}`}
          alt={data.alt}
          onError={() => setMissing(true)}
        />
      )}
      {data.url?.startsWith('https://') && (
        <a href={data.url} target="_blank" rel="noopener noreferrer">Open in Figma</a>
      )}
    </>
  )
}
