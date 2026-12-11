/**
 * GeoJSON boundaries for the four administrative zones in Solapur.
 *
 * Coordinates are formatted in standard GeoJSON [longitude, latitude] order.
 * Each zone polygon contains 5 coordinate pairs with the initial point repeated
 * to close the ring.
 */
export const ZONES_GEOJSON = {
  type: 'FeatureCollection',
  features: [
    {
      type: 'Feature',
      properties: {
        name: 'Zone A',
      },
      geometry: {
        type: 'Polygon',
        coordinates: [
          [
            [75.85, 17.66],
            [75.91, 17.66],
            [75.91, 17.715],
            [75.85, 17.715],
            [75.85, 17.66],
          ],
        ],
      },
    },
    {
      type: 'Feature',
      properties: {
        name: 'Zone B',
      },
      geometry: {
        type: 'Polygon',
        coordinates: [
          [
            [75.91, 17.66],
            [75.97, 17.66],
            [75.97, 17.715],
            [75.91, 17.715],
            [75.91, 17.66],
          ],
        ],
      },
    },
    {
      type: 'Feature',
      properties: {
        name: 'Zone C',
      },
      geometry: {
        type: 'Polygon',
        coordinates: [
          [
            [75.85, 17.62],
            [75.91, 17.62],
            [75.91, 17.66],
            [75.85, 17.66],
            [75.85, 17.62],
          ],
        ],
      },
    },
    {
      type: 'Feature',
      properties: {
        name: 'Zone D',
      },
      geometry: {
        type: 'Polygon',
        coordinates: [
          [
            [75.91, 17.62],
            [75.97, 17.62],
            [75.97, 17.66],
            [75.91, 17.66],
            [75.91, 17.62],
          ],
        ],
      },
    },
  ],
}
