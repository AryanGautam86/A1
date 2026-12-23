export type ItemsData = { items: { title: string; detail: string; url: string | null }[] }

/** Emails, events and files. */
export default function ItemsCard({ data }: { data: ItemsData }) {
  return (
    <ul className="items">
      {data.items.map((item, i) => (
        <li key={i}>
          {item.url?.startsWith('https://') ? (
            <a href={item.url} target="_blank" rel="noopener noreferrer">{item.title}</a>
          ) : (
            <strong>{item.title}</strong>
          )}
          <div className="detail">{item.detail}</div>
        </li>
      ))}
    </ul>
  )
}
