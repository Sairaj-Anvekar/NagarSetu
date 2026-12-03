import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { flushPromises, mount } from '@vue/test-utils'
import WorkerCameraCapture from '../WorkerCameraCapture.vue'

describe('WorkerCameraCapture', () => {
  let getUserMedia
  let stop
  let wrappers
  function render() {
    const wrapper = mount(WorkerCameraCapture)
    wrappers.push(wrapper)
    return wrapper
  }
  async function open(wrapper) {
    await wrapper.get('button').trigger('click')
    await flushPromises()
  }
  beforeEach(() => {
    wrappers = []
    stop = vi.fn()
    getUserMedia = vi.fn().mockResolvedValue({ getTracks: () => [{ stop }] })
    vi.stubGlobal('navigator', { mediaDevices: { getUserMedia } })
    vi.spyOn(HTMLMediaElement.prototype, 'play').mockResolvedValue()
  })
  afterEach(() => {
    wrappers.forEach((wrapper) => wrapper.unmount())
    vi.restoreAllMocks()
    vi.unstubAllGlobals()
  })

  it('requests only video after a tap and releases the camera on cancellation', async () => {
    const wrapper = render()
    expect(getUserMedia).not.toHaveBeenCalled()
    await open(wrapper)
    expect(getUserMedia).toHaveBeenCalledWith({ audio: false, video: { facingMode: { ideal: 'environment' } } })
    expect(wrapper.get('video').element.srcObject).toBeTruthy()
    expect(wrapper.get('button').attributes('disabled')).toBeDefined()
    await wrapper.get('video').trigger('loadeddata')
    expect(wrapper.get('button').attributes('disabled')).toBeUndefined()
    await wrapper.findAll('button')[1].trigger('click')
    expect(stop).toHaveBeenCalledTimes(1)
    expect(wrapper.find('video').exists()).toBe(false)
    expect(wrapper.emitted('photo')).toBeUndefined()
    expect(wrapper.emitted('active')).toEqual([[true], [false]])
  })

  it.each(['NotAllowedError', 'NotFoundError', 'NotReadableError'])('shows a useful error for %s and allows retry', async (name) => {
    getUserMedia.mockRejectedValueOnce(Object.assign(new Error(), { name }))
    const wrapper = render()
    await open(wrapper)
    expect(wrapper.get('[role="alert"]').text()).toContain('photo below')
    expect(wrapper.find('video').exists()).toBe(false)
    await open(wrapper)
    expect(wrapper.find('video').exists()).toBe(true)
    expect(wrapper.find('[role="alert"]').exists()).toBe(false)
  })

  it('shows a fallback when camera access is unsupported', async () => {
    vi.stubGlobal('navigator', {})
    const wrapper = render()
    await open(wrapper)
    expect(wrapper.get('[role="alert"]').text()).toContain('Camera access is unavailable')
  })

  it('stops a stream returned after cancellation', async () => {
    let resolve
    getUserMedia.mockReturnValueOnce(new Promise((done) => { resolve = done }))
    const wrapper = render()
    await open(wrapper)
    await wrapper.findAll('button')[1].trigger('click')
    resolve({ getTracks: () => [{ stop }] })
    await flushPromises()
    expect(stop).toHaveBeenCalledTimes(1)
    expect(wrapper.find('video').exists()).toBe(false)
  })

  it('releases the camera on navigation away', async () => {
    const wrapper = render()
    await open(wrapper)
    wrapper.unmount()
    expect(stop).toHaveBeenCalledTimes(1)
  })

  it('captures a JPEG and stops the stream before handing it to the form', async () => {
    const drawImage = vi.fn()
    vi.spyOn(HTMLCanvasElement.prototype, 'getContext').mockReturnValue({ drawImage })
    vi.spyOn(HTMLCanvasElement.prototype, 'toBlob').mockImplementation((callback) => callback(new Blob(['photo'], { type: 'image/jpeg' })))
    const wrapper = render()
    await open(wrapper)
    const video = wrapper.get('video')
    Object.defineProperties(video.element, { videoWidth: { value: 1920 }, videoHeight: { value: 1080 } })
    await video.trigger('loadeddata')
    await wrapper.get('button').trigger('click')
    await flushPromises()
    const photo = wrapper.emitted('photo')[0][0]
    expect(photo).toBeInstanceOf(File)
    expect(photo.type).toBe('image/jpeg')
    expect(drawImage).toHaveBeenCalledWith(video.element, 0, 0, 1600, 900)
    expect(stop).toHaveBeenCalledTimes(1)
    expect(wrapper.find('video').exists()).toBe(false)
  })

  it('keeps capture retryable if image encoding fails', async () => {
    vi.spyOn(HTMLCanvasElement.prototype, 'getContext').mockReturnValue({ drawImage: vi.fn() })
    vi.spyOn(HTMLCanvasElement.prototype, 'toBlob').mockImplementation((callback) => callback(null))
    const wrapper = render()
    await open(wrapper)
    const video = wrapper.get('video')
    Object.defineProperties(video.element, { videoWidth: { value: 640 }, videoHeight: { value: 480 } })
    await video.trigger('loadeddata')
    await wrapper.get('button').trigger('click')
    await flushPromises()
    expect(wrapper.get('[role="alert"]').text()).toContain('Could not capture')
    expect(wrapper.get('button').attributes('disabled')).toBeUndefined()
    expect(wrapper.emitted('photo')).toBeUndefined()
  })
})
