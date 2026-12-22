import { useState } from 'react'
import { useQuery } from '@tanstack/react-query'
import { Alert, Button, Card, Empty, Segmented, Space, Spin, Table, Tag, Typography, theme } from 'antd'
import { useTranslation } from 'react-i18next'
import { getAnalytics, type AnalyticsPeriod } from '@/api'
import { formatDateTimeUtc, formatNumber } from '@/i18n/format'
import { translateApiError, translateReason } from '@/i18n/errors'

export function AnalyticsPage() {
  const { t } = useTranslation()
  const { token } = theme.useToken()
  const [period, setPeriod] = useState<AnalyticsPeriod>('7d')
  const query = useQuery({ queryKey: ['analytics', period], queryFn: () => getAnalytics(period) })
  const data = query.data
  const max = Math.max(1, ...(data?.entriesOverTime.map((b) => b.entries) ?? []))
  return <div>
    <Typography.Title level={2}>{t('nav.analytics')}</Typography.Title>
    <Space direction="vertical" size={16} style={{ width: '100%' }}>
      <div><Typography.Text>{t('analytics.period')}: </Typography.Text><Segmented aria-label={t('analytics.period')} value={period} onChange={(v) => setPeriod(v as AnalyticsPeriod)} options={(['24h', '7d', '30d'] as const).map((value) => ({ value, label: t(`analytics.${value}`) }))} /></div>
      {query.isLoading && <Spin aria-label={t('common.loading')} />}
      {query.isError && <Alert type="error" showIcon message={translateApiError(query.error, t)} action={<Button onClick={() => query.refetch()}>{t('analytics.retry')}</Button>} />}
      {data && <>
        <Typography.Text type="secondary">{t('analytics.range')}: {formatDateTimeUtc(data.start)} – {formatDateTimeUtc(data.end)}</Typography.Text>
        <Card title={t('analytics.entriesOverTime')}>
          {data.entriesOverTime.some((b) => b.entries > 0) ? <div aria-hidden="true" style={{ display: 'flex', alignItems: 'end', gap: 4, height: 160, borderBottom: `1px solid ${token.colorBorder}`, marginBottom: 16 }}>
            {data.entriesOverTime.map((b) => <div key={b.start} title={`${formatDateTimeUtc(b.start)}: ${formatNumber(b.entries)}`} style={{ flex: 1, height: `${b.entries / max * 100}%`, background: token.colorPrimary }} />)}
          </div> : <Empty description={t('analytics.noActivity')} />}
          <Table size="small" rowKey="start" pagination={false} dataSource={data.entriesOverTime} columns={[
            { title: t('analytics.bucketStart'), dataIndex: 'start', render: (v: string) => formatDateTimeUtc(v) },
            { title: t('analytics.entries'), dataIndex: 'entries', render: (v: number) => formatNumber(v) },
          ]} />
        </Card>
        <Card title={t('analytics.denials')}><Table size="small" rowKey="reason" pagination={false} dataSource={data.denialsByReason} locale={{ emptyText: <Empty description={t('analytics.noDenials')} /> }} columns={[
          { title: t('analytics.reason'), dataIndex: 'reason', render: (v: string) => v === 'UNSPECIFIED' ? t('analytics.unspecified') : translateReason(v, t) },
          { title: t('analytics.count'), dataIndex: 'count', render: (v: number) => formatNumber(v) },
        ]} /></Card>
        <Card title={t('analytics.rooms')}><Table size="small" rowKey={(r) => r.roomCode ?? '__unknown__'} pagination={false} dataSource={data.rooms} locale={{ emptyText: <Empty description={t('analytics.noRooms')} /> }} columns={[
          { title: t('common.room'), render: (_, r) => r.roomCode ? <span>{r.roomName} <Tag>{r.roomCode}</Tag></span> : t('analytics.unknownRoom') },
          { title: t('analytics.entries'), dataIndex: 'entries', render: (v: number) => formatNumber(v) },
          { title: t('analytics.averageStay'), dataIndex: 'averageStaySeconds', render: (v: number | null) => v === null ? '—' : t('analytics.seconds', { count: formatNumber(v) }) },
          { title: t('analytics.completedStays'), dataIndex: 'completedStays', render: (v: number) => formatNumber(v) },
        ]} /></Card>
      </>}
    </Space>
  </div>
}
