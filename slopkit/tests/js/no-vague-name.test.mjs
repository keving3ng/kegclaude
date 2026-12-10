import { noVagueName } from "../../eslint/rules/no-vague-name.js";
import { inRepo, ruleTester } from "./rule-tester.mjs";

const NAMES = [{ names: ["data", "info", "check", "process", "fetchData"] }];
const FILE = inRepo("src/web/page.ts");
const vague = (...names) => names.map((name) => ({ messageId: "vague", data: { name } }));
const valid = (code) => ({ code, options: NAMES, filename: FILE });
const invalid = (code, ...names) => ({ code, options: NAMES, filename: FILE, errors: vague(...names) });

ruleTester.run("keg/no-vague-name", noVagueName, {
  valid: [
    // A property name is set by the shape it belongs to, often someone else's API.
    valid("interface InsightsBody { data?: string[] } export type { InsightsBody };"),
    valid("export const button = { label: 'Approve', data: 'approve:3' };"),
    valid("export function body(value: string): string { return JSON.stringify({ data: { value } }); }"),
    valid("export function size(reply: { data: string[] }): number { return reply.data.length; }"),
    valid("declare function useApi(): { data: string[] }; const { data: posts } = useApi(); export { posts };"),
    valid("class Reply { data = 1; check(): number { return this.data; } } export { Reply };"),
    // Reading a global or an import is not naming anything.
    valid("export const home = process.env.HOME;"),
    valid("import { data } from './fixtures'; export const rows = data;"),
    valid("export const invoices = [1]; export function loadInvoices(): number[] { return invoices; }"),
  ],
  invalid: [
    invalid("const data = [1]; export { data };", "data"),
    invalid("export function size(data: string[]): number { return data.length; }", "data"),
    invalid("export function fetchData(): number { return 1; }", "fetchData"),
    invalid("export const check = (info: string): string => info;", "check", "info"),
    invalid("declare function useApi(): { data: string[] }; const { data } = useApi(); export { data };", "data"),
    invalid("export function first([info]: string[]): string | undefined { return info; }", "info"),
    invalid("try { run(); } catch (info) { throw info; } declare function run(): void;", "info"),
    invalid("type data = string; class process {} export type { data }; export { process };", "data", "process"),
    invalid("export function total(...data: number[]): number { return data.length; }", "data"),
  ],
});
