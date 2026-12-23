import L from 'leaflet'
import 'leaflet/dist/leaflet.css'
import { useEffect, useRef } from 'react'

// Free tiles for light personal use: https://operations.osmfoundation.org/policies/tiles/
const TILES = import.meta.env.VITE_MAP_TILES ?? 'https://tile.openstreetmap.org/{z}/{x}/{y}.png'
const CREDIT =
  '&copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a> contributors, ' +
  '<a href="https://www.openstreetmap.org/fixthemap">report a map issue</a>'

type Position = [number, number]

type Place = {
  number: number
  name: string
  address: string
  latitude: number
  longitude: number
  distance?: string
  website: string | null
  phone: string | null
  hours: string | null
}

export type MapData = {
  places: Place[]
  me?: Position
  line?: Position[]
  route?: { distance: string; duration: string; mode: 'car' | 'bike' | 'foot' }
}

const TRAVEL_MODE = { car: 'driving', bike: 'bicycling', foot: 'walking' }
const BY = { car: 'by car', bike: 'by bicycle', foot: 'on foot' }

function googleMapsLink(data: MapData, place: Place) {
  const url = new URL('https://www.google.com/maps/dir/?api=1')
  const first = data.places[0]
  // With two places the first is the start. Otherwise Google starts from the user.
  if (data.route && place !== first) {
    url.searchParams.set('origin', `${first.latitude},${first.longitude}`)
  }
  url.searchParams.set('destination', `${place.latitude},${place.longitude}`)
  if (data.route) url.searchParams.set('travelmode', TRAVEL_MODE[data.route.mode])
  return url.href
}

export default function MapCard({ data }: { data: MapData }) {
  const box = useRef<HTMLDivElement>(null)

  useEffect(() => {
    if (!box.current) return
    const map = L.map(box.current, { scrollWheelZoom: false })
    L.tileLayer(TILES, { maxZoom: 19, attribution: CREDIT }).addTo(map)

    const points: Position[] = [...(data.line ?? [])]
    if (data.line) L.polyline(data.line, { color: '#1f5fd1', weight: 5 }).addTo(map)
    for (const place of data.places) {
      const position: Position = [place.latitude, place.longitude]
      points.push(position)
      const label = document.createElement('span')
      label.textContent = place.name
      L.marker(position, {
        icon: L.divIcon({ className: 'pin', html: String(place.number), iconSize: [26, 26] }),
        title: place.name,
        alt: place.name,
      })
        .bindPopup(label)
        .addTo(map)
    }
    if (data.me) {
      points.push(data.me)
      L.circleMarker(data.me, { radius: 8, color: '#fff', fillColor: '#b3261e', fillOpacity: 1 })
        .bindPopup('You are here (approximate)')
        .addTo(map)
    }
    if (points.length) map.fitBounds(L.latLngBounds(points), { padding: [24, 24], maxZoom: 16 })
    return () => void map.remove()
  }, [data])

  return (
    <>
      <div ref={box} className="map" role="region" aria-label="Map" />
      {data.route && (
        <p className="route">
          <strong>{data.route.duration}</strong>, {data.route.distance} {BY[data.route.mode]}, without
          traffic
        </p>
      )}
      <ol className="places">
        {data.places.map((place) => (
          <li key={place.number}>
            <strong>{place.name}</strong>
            {place.distance && ` · ${place.distance}`}
            <div className="detail">
              {place.hours && <span>{place.hours}</span>}
              {place.phone && <span>{place.phone}</span>}
              {place.website && (
                <a href={place.website} target="_blank" rel="noopener noreferrer">Website</a>
              )}
              <a href={googleMapsLink(data, place)} target="_blank" rel="noopener noreferrer">
                Directions in Google Maps
              </a>
            </div>
          </li>
        ))}
      </ol>
    </>
  )
}
