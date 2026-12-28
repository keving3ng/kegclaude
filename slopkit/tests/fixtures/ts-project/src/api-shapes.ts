export interface InsightsBody {
  data?: string[];
  info: string;
}

export function firstRow(body: InsightsBody): string | undefined {
  return body.data?.[0];
}
