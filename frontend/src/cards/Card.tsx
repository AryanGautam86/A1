import type { Artifact } from '../lib/api'
import ChartCard, { type ChartData } from './ChartCard'
import ImageCard, { type ImageData } from './ImageCard'
import LinkCard, { type LinkData } from './LinkCard'
import ItemsCard, { type ItemsData } from './ItemsCard'
import MapCard, { type MapData } from './MapCard'
import PhotoCard, { type PhotoData } from './PhotoCard'
import SourcesCard, { type SourcesData } from './SourcesCard'
import TableCard, { type TableData } from './TableCard'

function Body({ card }: { card: Artifact }) {
  switch (card.type) {
    case 'map':
      return <MapCard data={card.data as MapData} />
    case 'sources':
      return <SourcesCard data={card.data as SourcesData} />
    case 'chart':
      return <ChartCard data={card.data as ChartData} />
    case 'table':
      return <TableCard data={card.data as TableData} />
    case 'image':
      return <ImageCard data={card.data as ImageData} />
    case 'photo':
      return <PhotoCard data={card.data as PhotoData} title={card.title} />
    case 'link':
      return <LinkCard data={card.data as LinkData} />
    case 'items':
      return <ItemsCard data={card.data as ItemsData} />
    default:
      return <p>This card cannot be shown.</p>
  }
}

export default function Card({ card }: { card: Artifact }) {
  return (
    <article className="card">
      <h2>{card.type === 'sources' ? `Sources: ${card.title}` : card.title}</h2>
      <Body card={card} />
    </article>
  )
}
