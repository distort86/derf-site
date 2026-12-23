export const DAILY_PROPOSAL_KEY = "shorts/daily/proposal";
export const DAILY_APPROVAL_KEY = "shorts/daily/approval";

type JsonPrimitive = string | number | boolean | null;
export type JsonValue = JsonPrimitive | JsonValue[] | { [key: string]: JsonValue };

export function toJsonValue(value: unknown): JsonValue {
  return JSON.parse(JSON.stringify(value)) as JsonValue;
}

export type DailyProposal = {
  date: string;
  status: string;
  clip: { [key: string]: JsonValue } | null;
  seo: { [key: string]: JsonValue } | null;
  skipped?: { [key: string]: JsonValue }[];
  preparedAt: string;
};

export type DailyApproval = {
  date: string;
  approved: boolean;
  approvedAt: string;
  ownerNote?: string;
  platforms?: string[];
};