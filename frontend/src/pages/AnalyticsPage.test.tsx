import { beforeEach, describe, expect, it, vi } from 'vitest'
import { screen, waitFor } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { renderApp, setBrowserLanguages } from '@/test/renderApp'
import { getAnalytics, type Analytics } from '@/api'

vi.mock('@/api', async (importOriginal) => ({ ...await importOriginal<typeof import('@/api')>(), getAnalytics: vi.fn() }))
const mockGet = vi.mocked(getAnalytics)
const report = (period: Analytics['period'], entries = 3): Analytics => ({
  period, start: '2026-06-02T12:00:00Z', end: '2026-06-03T12:00:00Z', bucketSeconds: 3600,
  entriesOverTime: [{ start: '2026-06-02T12:00:00Z', entries }],
  denialsByReason: [{ reason: 'INVALID_ROOM_PIN', count: 2 }],
  rooms: [{ roomCode: 'LAB', roomName: 'Lab', entries, averageStaySeconds: 900, completedStays: 2 }],
})
beforeEach(() => { localStorage.setItem('pinpad-locale', 'en'); setBrowserLanguages(['en']); mockGet.mockReset() })
// three full tables per window: slow on a busy machine
describe('Analytics page', { timeout: 20_000 }, () => {
  it('renders metrics and switches windows', async () => {
    mockGet.mockImplementation(async (period) => report(period))
    renderApp('/analytics')
    expect(await screen.findByText('Lab')).toBeInTheDocument()
    expect(screen.getByText('The room PIN is incorrect.')).toBeInTheDocument()
    expect(screen.getByText('15 min')).toBeInTheDocument()
    expect(screen.getByText('2026-06-02 12:00:00')).toBeInTheDocument()
    await userEvent.click(screen.getByText('Last 24 hours'))
    await waitFor(() => expect(mockGet).toHaveBeenCalledWith('24h'))
    await userEvent.click(screen.getByText('Last 30 days'))
    await waitFor(() => expect(mockGet).toHaveBeenCalledWith('30d'))
  })
  it('isolates late responses from the selected period', async () => {
    let resolveOld!: (value: Analytics) => void
    mockGet.mockImplementation((period) => period === '7d' ? new Promise((resolve) => { resolveOld = resolve }) : Promise.resolve(report(period, 42)))
    renderApp('/analytics')
    await userEvent.click(screen.getByText('Last 24 hours'))
    expect(await screen.findAllByText('42')).toHaveLength(2)
    resolveOld(report('7d', 99))
    await waitFor(() => expect(screen.queryByText('99')).not.toBeInTheDocument())
    expect(screen.getAllByText('42')).toHaveLength(2)
  })
  it('shows loading and localized errors', async () => {
    let reject!: (reason: Error) => void
    mockGet.mockReturnValue(new Promise((_, r) => { reject = r }))
    renderApp('/analytics')
    expect(screen.getByLabelText('Loading')).toBeInTheDocument()
    reject(new Error('failure'))
    expect(await screen.findByText('Something went wrong. Please try again.')).toBeInTheDocument()
  })
  it('shows empty states and zero buckets', async () => {
    mockGet.mockResolvedValue({ ...report('7d', 0), denialsByReason: [], rooms: [] })
    renderApp('/analytics')
    expect(await screen.findByText('No activity in this period')).toBeInTheDocument()
    expect(screen.getByText('No denials in this period')).toBeInTheDocument()
    expect(screen.getByText('No room activity in this period')).toBeInTheDocument()
    expect(screen.getByText('0')).toBeInTheDocument()
  })
})
