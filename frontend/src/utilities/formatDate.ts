export function formatDateTime(value: string | null | undefined): string {
  if (!value) {
    return 'Not yet'
  }
  const date = new Date(value)
  if (Number.isNaN(date.getTime())) {
    return 'Not yet'
  }
  return new Intl.DateTimeFormat('en-NG', {
    day: 'numeric',
    month: 'short',
    year: 'numeric',
    hour: 'numeric',
    minute: '2-digit',
    timeZone: 'Africa/Lagos',
  }).format(date)
}
