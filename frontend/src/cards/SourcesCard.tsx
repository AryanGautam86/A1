export type SourcesData = { sources: { number: number; title: string; url: string }[] }

export default function SourcesCard({ data }: { data: SourcesData }) {
  return (
    <ol className="sources">
      {data.sources
        .filter((source) => /^https?:\/\//.test(source.url))
        .map((source) => (
          <li key={source.number} value={source.number}>
            <a href={source.url} target="_blank" rel="noopener noreferrer">{source.title}</a>
            <div className="detail">{new URL(source.url).hostname}</div>
          </li>
        ))}
    </ol>
  )
}
