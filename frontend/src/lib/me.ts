// The person who is logged in, for every page: a change of the name or picture shows everywhere.

import { useSyncExternalStore } from 'react'
import type { User } from './api'

export type Me = User & { pictureVersion: number }

let me: Me | null = null
const listeners = new Set<() => void>()

export function setMe(user: User | null) {
  me = user && { ...user, pictureVersion: me?.id === user.id ? me.pictureVersion : Date.now() }
  listeners.forEach((changed) => changed())
}

function update(change: Partial<Me>) {
  if (!me) return
  me = { ...me, ...change }
  listeners.forEach((changed) => changed())
}

export const useMe = () =>
  useSyncExternalStore((changed) => {
    listeners.add(changed)
    return () => listeners.delete(changed)
  }, () => me)

const SIZE = 256

/** Makes the picture small and square (the middle of it), then saves it. */
export async function savePicture(file: File) {
  if (!file.type.startsWith('image/')) throw new Error('Please choose a picture.')
  const image = await createImageBitmap(file).catch(() => {
    throw new Error('This picture could not be opened. Try a JPG or PNG.')
  })
  const side = Math.min(image.width, image.height)
  const canvas = document.createElement('canvas')
  canvas.width = canvas.height = SIZE
  canvas.getContext('2d')!.drawImage(
    image, (image.width - side) / 2, (image.height - side) / 2, side, side, 0, 0, SIZE, SIZE,
  )
  image.close()
  const blob = await new Promise<Blob | null>((done) => canvas.toBlob(done, 'image/jpeg', 0.85))
  if (!blob) throw new Error('This picture could not be saved.')
  const response = await fetch('/api/profile/picture', { method: 'PUT', headers: { 'Content-Type': 'image/jpeg' }, body: blob })
  if (!response.ok) throw new Error('The picture could not be saved. Please try again.')
  update({ picture: true, pictureVersion: Date.now() })
}

export async function removePicture() {
  const response = await fetch('/api/profile/picture', { method: 'DELETE' })
  if (!response.ok) throw new Error('The picture could not be removed. Please try again.')
  update({ picture: false, pictureVersion: Date.now() })
}

export async function saveName(name: string) {
  const response = await fetch('/api/profile/name', {
    method: 'PUT', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ name }),
  })
  if (!response.ok) throw new Error('The name could not be saved. Please try again.')
  update({ name: (await response.json()).name })
}
