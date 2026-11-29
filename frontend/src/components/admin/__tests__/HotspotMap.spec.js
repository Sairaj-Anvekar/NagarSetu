import { beforeEach, describe, expect, it, vi } from 'vitest'
import { mount } from '@vue/test-utils'
import L from 'leaflet'
import HotspotMap from '../HotspotMap.vue'

vi.mock('leaflet', () => {
  const mockMap = {
    setView: vi.fn().mockReturnThis(),
    fitBounds: vi.fn().mockReturnThis(),
    remove: vi.fn(),
    getZoom: vi.fn(() => 13),
    invalidateSize: vi.fn(),
  }

  const mockTileLayer = {
    addTo: vi.fn().mockReturnThis(),
  }

  const mockLayerGroup = {
    addTo: vi.fn().mockReturnThis(),
    clearLayers: vi.fn().mockReturnThis(),
  }

  const mockGeoJsonLayer = {
    addTo: vi.fn().mockReturnThis(),
    remove: vi.fn().mockReturnThis(),
  }

  const mockCircleMarker = {
    bindPopup: vi.fn().mockReturnThis(),
    addTo: vi.fn().mockReturnThis(),
    on: vi.fn().mockReturnThis(),
    openPopup: vi.fn().mockReturnThis(),
  }

  const mockPinMarker = {
    bindPopup: vi.fn().mockReturnThis(),
    addTo: vi.fn().mockReturnThis(),
    on: vi.fn().mockReturnThis(),
    openPopup: vi.fn().mockReturnThis(),
  }

  return {
    default: {
      map: vi.fn(() => mockMap),
      tileLayer: vi.fn(() => mockTileLayer),
      layerGroup: vi.fn(() => mockLayerGroup),
      geoJSON: vi.fn((geojson, options) => {
        if (
          options &&
          typeof options.onEachFeature === 'function' &&
          Array.isArray(geojson?.features)
        ) {
          geojson.features.forEach((feature) => {
            const dummyLayer = {
              bindTooltip: vi.fn().mockReturnThis(),
              getCenter: vi.fn(),
            }
            options.onEachFeature(feature, dummyLayer)
          })
        }
        return mockGeoJsonLayer
      }),
      circleMarker: vi.fn(() => mockCircleMarker),
      marker: vi.fn(() => mockPinMarker),
      divIcon: vi.fn((opts) => opts),
      latLngBounds: vi.fn((coords) => ({ coords })),
      latLng: vi.fn((lat, lng) => ({ lat, lng })),
    },
  }
})

describe('HotspotMap - Map initialization and tile layer', () => {
  beforeEach(() => {
    vi.clearAllMocks()
  })

  it('creates a map on mount centered on the default view', () => {
    const wrapper = mount(HotspotMap, {
      props: { hotspots: [] },
    })

    expect(L.map).toHaveBeenCalledTimes(1)
    expect(L.map).toHaveBeenCalledWith(wrapper.find('.hotspot-map').element)

    const mapInstance = L.map.mock.results[0].value
    expect(mapInstance.setView).toHaveBeenCalledWith([17.68, 75.88], 13)
  })

  it('adds an OpenStreetMap tile layer with required attribution', () => {
    mount(HotspotMap, {
      props: { hotspots: [] },
    })

    expect(L.tileLayer).toHaveBeenCalledTimes(1)
    const [tileUrl, options] = L.tileLayer.mock.calls[0]

    expect(tileUrl).toContain('tile.openstreetmap.org')
    expect(options.attribution).toContain('OpenStreetMap')

    const tileLayerInstance = L.tileLayer.mock.results[0].value
    const mapInstance = L.map.mock.results[0].value
    expect(tileLayerInstance.addTo).toHaveBeenCalledWith(mapInstance)
  })
})

describe('HotspotMap - Markers, bounds, and prop updates', () => {
  beforeEach(() => {
    vi.clearAllMocks()
  })

  it('creates one circleMarker per valid hotspot with radius that grows with count and stays clamped', () => {
    const hotspots = [
      { id: 'h-1', lat: 17.68, lng: 75.88, count: 1, label: 'Hotspot 1', category: 'Garbage' },
      { id: 'h-2', lat: 17.67, lng: 75.87, count: 10, label: 'Hotspot 2', category: 'Drainage' },
      { id: 'h-3', lat: 17.66, lng: 75.86, count: 50, label: 'Hotspot 3', category: 'Roads' },
      { id: 'h-4', lat: 17.65, lng: 75.85, count: 0, label: 'Hotspot 4', category: '' },
    ]

    mount(HotspotMap, {
      props: { hotspots },
    })

    expect(L.circleMarker).toHaveBeenCalledTimes(4)

    const calls = L.circleMarker.mock.calls
    const radius1 = calls[0][1].radius
    const radius2 = calls[1][1].radius
    const radius3 = calls[2][1].radius
    const radius4 = calls[3][1].radius

    expect(radius1).toBeGreaterThanOrEqual(10)
    expect(radius2).toBeGreaterThan(radius1)
    expect(radius3).toBe(32)
    expect(radius4).toBe(10)
    expect(radius3).toBeLessThanOrEqual(32)

    const markerInstance = L.circleMarker.mock.results[0].value
    expect(markerInstance.bindPopup).toHaveBeenCalledTimes(4)
    const popupHtml = markerInstance.bindPopup.mock.calls[0][0]
    expect(popupHtml).toContain('Hotspot 1')
    expect(popupHtml).toContain('1 complaint')
    expect(popupHtml).toContain('Garbage')
  })

  it('fits bounds when hotspots exist and falls back to default view when empty', () => {
    const hotspots = [
      { id: 'h-1', lat: 17.68, lng: 75.88, count: 5, label: 'Hotspot 1' },
      { id: 'h-2', lat: 17.66, lng: 75.85, count: 3, label: 'Hotspot 2' },
    ]

    mount(HotspotMap, {
      props: { hotspots },
    })

    expect(L.latLngBounds).toHaveBeenCalledWith([
      [17.68, 75.88],
      [17.66, 75.85],
    ])

    const mapInstance = L.map.mock.results[0].value
    expect(mapInstance.fitBounds).toHaveBeenCalledWith(expect.any(Object), {
      padding: [40, 40],
      maxZoom: 16,
    })
  })

  it('redraws markers and recalculates bounds when hotspots prop changes', async () => {
    const initial = [{ id: 'h-1', lat: 17.68, lng: 75.88, count: 2, label: 'Hotspot 1' }]

    const wrapper = mount(HotspotMap, {
      props: { hotspots: initial },
    })

    expect(L.circleMarker).toHaveBeenCalledTimes(1)

    const layerGroupInstance = L.layerGroup.mock.results[0].value
    L.circleMarker.mockClear()
    layerGroupInstance.clearLayers.mockClear()

    const updated = [
      { id: 'h-1', lat: 17.68, lng: 75.88, count: 2, label: 'Hotspot 1' },
      { id: 'h-2', lat: 17.69, lng: 75.89, count: 7, label: 'Hotspot 2' },
    ]

    await wrapper.setProps({ hotspots: updated })

    expect(layerGroupInstance.clearLayers).toHaveBeenCalledTimes(1)
    expect(L.circleMarker).toHaveBeenCalledTimes(2)
  })

  it('calls map.remove when the component is unmounted to prevent leaks', () => {
    const wrapper = mount(HotspotMap, {
      props: { hotspots: [] },
    })

    const mapInstance = L.map.mock.results[0].value
    expect(mapInstance.remove).not.toHaveBeenCalled()

    wrapper.unmount()

    expect(mapInstance.remove).toHaveBeenCalledTimes(1)
  })
})

describe('HotspotMap - Numbered pins, selection, and interactions', () => {
  beforeEach(() => {
    vi.clearAllMocks()
  })

  it('creates numbered pin markers with custom divIcon for each valid hotspot', () => {
    const hotspots = [
      { id: 'h-1', lat: 17.68, lng: 75.88, count: 20, label: 'Area A' },
      { id: 'h-2', lat: 17.67, lng: 75.87, count: 5, label: 'Area B' },
    ]

    mount(HotspotMap, {
      props: { hotspots },
    })

    expect(L.marker).toHaveBeenCalledTimes(2)
    expect(L.divIcon).toHaveBeenCalledTimes(2)

    const divIconCalls = L.divIcon.mock.calls
    expect(divIconCalls[0][0].html).toContain('ns-hotspot-pin')
    expect(divIconCalls[0][0].html).toContain('rank 1')
    expect(divIconCalls[1][0].html).toContain('rank 2')
  })

  it('emits select event when a marker is clicked', () => {
    const hotspots = [{ id: 'h-100', lat: 17.68, lng: 75.88, count: 12, label: 'Market Depot' }]

    const wrapper = mount(HotspotMap, {
      props: { hotspots },
    })

    const markerInstance = L.circleMarker.mock.results[0].value
    expect(markerInstance.on).toHaveBeenCalledWith('click', expect.any(Function))

    // Trigger click callback
    const clickHandler = markerInstance.on.mock.calls.find((call) => call[0] === 'click')?.[1]
    expect(clickHandler).toBeDefined()
    clickHandler()

    expect(wrapper.emitted('select')).toBeTruthy()
    expect(wrapper.emitted('select')[0]).toEqual(['h-100'])
  })

  it('centers map and opens popup when selectedHotspotId prop updates', async () => {
    const hotspots = [
      { id: 'h-1', lat: 17.68, lng: 75.88, count: 15, label: 'Hotspot 1' },
      { id: 'h-2', lat: 17.67, lng: 75.87, count: 8, label: 'Hotspot 2' },
    ]

    const wrapper = mount(HotspotMap, {
      props: { hotspots, selectedHotspotId: null },
    })

    const mapInstance = L.map.mock.results[0].value

    await wrapper.setProps({ selectedHotspotId: 'h-2' })

    expect(mapInstance.setView).toHaveBeenCalledWith(
      [17.67, 75.87],
      expect.any(Number),
      expect.any(Object),
    )
  })
})

describe('HotspotMap - Zone boundaries GeoJSON layer', () => {
  beforeEach(() => {
    vi.clearAllMocks()
  })

  it('creates the zone layer from ZONES_GEOJSON with 4 features and interactive: false', () => {
    mount(HotspotMap, {
      props: { hotspots: [] },
    })

    expect(L.geoJSON).toHaveBeenCalledTimes(1)
    const [geojsonArg, optionsArg] = L.geoJSON.mock.calls[0]
    expect(geojsonArg).toBeDefined()
    expect(geojsonArg.features).toHaveLength(4)
    expect(optionsArg.interactive).toBe(false)
  })

  it('adds the zone layer to the map once on mount and configures dashed styling and tooltip', () => {
    mount(HotspotMap, {
      props: { hotspots: [] },
    })

    const geoJsonLayerInstance = L.geoJSON.mock.results[0].value
    const mapInstance = L.map.mock.results[0].value
    expect(geoJsonLayerInstance.addTo).toHaveBeenCalledWith(mapInstance)

    const [, options] = L.geoJSON.mock.calls[0]
    expect(typeof options.style).toBe('function')
    const styleObj = options.style()
    expect(styleObj.color).toBe('#0B7285')
    expect(styleObj.dashArray).toBe('6 6')
    expect(styleObj.weight).toBe(2)
    expect(styleObj.fillOpacity).toBeCloseTo(0.04)
    expect(styleObj.interactive).toBe(false)
  })

  it('renders zone outlines even when the map has no hotspots', () => {
    mount(HotspotMap, {
      props: { hotspots: [] },
    })

    expect(L.geoJSON).toHaveBeenCalledTimes(1)
    const geoJsonLayerInstance = L.geoJSON.mock.results[0].value
    const mapInstance = L.map.mock.results[0].value
    expect(geoJsonLayerInstance.addTo).toHaveBeenCalledWith(mapInstance)
  })

  it('cleans up the zone layer when the component is unmounted', () => {
    const wrapper = mount(HotspotMap, {
      props: { hotspots: [] },
    })

    const geoJsonLayerInstance = L.geoJSON.mock.results[0].value
    expect(geoJsonLayerInstance.remove).not.toHaveBeenCalled()

    wrapper.unmount()

    expect(geoJsonLayerInstance.remove).toHaveBeenCalledTimes(1)
  })
})
