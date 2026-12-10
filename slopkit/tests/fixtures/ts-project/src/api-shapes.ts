// Property names that an outside API sets are not the author's choice.
export interface InsightsBody {
  data?: string[];
  info: string;
}

export function firstRow(body: InsightsBody): string | undefined {
  return body.data?.[0];
}
