import { describe, expect, it } from 'vitest'
import { ZONES_GEOJSON } from '../zonesGeoJson'

describe('zonesGeoJson constant', () => {
  it('exports a valid FeatureCollection with exactly 4 zone features', () => {
    expect(ZONES_GEOJSON).toBeDefined()
    expect(ZONES_GEOJSON.type).toBe('FeatureCollection')
    expect(Array.isArray(ZONES_GEOJSON.features)).toBe(true)
    expect(ZONES_GEOJSON.features).toHaveLength(4)
  })

  it('contains features named Zone A, Zone B, Zone C, and Zone D in order', () => {
    const names = ZONES_GEOJSON.features.map((f) => f.properties?.name)
    expect(names).toEqual(['Zone A', 'Zone B', 'Zone C', 'Zone D'])
  })

  it('ensures each feature is a Polygon with a single closed ring of 5 points', () => {
    ZONES_GEOJSON.features.forEach((feature) => {
      expect(feature.type).toBe('Feature')
      expect(feature.geometry.type).toBe('Polygon')
      expect(Array.isArray(feature.geometry.coordinates)).toBe(true)
      expect(feature.geometry.coordinates).toHaveLength(1)

      const ring = feature.geometry.coordinates[0]
      expect(ring).toHaveLength(5)

      // First point repeated at the end to form a closed ring
      const firstPoint = ring[0]
      const lastPoint = ring[4]
      expect(firstPoint[0]).toBe(lastPoint[0])
      expect(firstPoint[1]).toBe(lastPoint[1])
    })
  })

  it('ensures all coordinates are [lng, lat] bounded by Solapur bounds (lng: 75.85-75.97, lat: 17.62-17.715)', () => {
    ZONES_GEOJSON.features.forEach((feature) => {
      const ring = feature.geometry.coordinates[0]
      ring.forEach(([lng, lat]) => {
        expect(typeof lng).toBe('number')
        expect(typeof lat).toBe('number')

        expect(lng).toBeGreaterThanOrEqual(75.85)
        expect(lng).toBeLessThanOrEqual(75.97)

        expect(lat).toBeGreaterThanOrEqual(17.62)
        expect(lat).toBeLessThanOrEqual(17.715)
      })
    })
  })
})
