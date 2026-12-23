import { spawnSync } from "node:child_process";
import { shortsCliPath } from "./repo.js";

export type CliResult = {
  ok: boolean;
  exitCode: number;
  stdout: string;
  stderr: string;
  json?: unknown;
};

export function runShortsCli(args: string[]): CliResult {
  const script = shortsCliPath();
  const completed = spawnSync(script, args, {
    encoding: "utf-8",
    maxBuffer: 10 * 1024 * 1024,
  });
  const stdout = (completed.stdout ?? "").trim();
  const stderr = (completed.stderr ?? "").trim();
  let json: unknown;
  if (stdout) {
    try {
      json = JSON.parse(stdout);
    } catch {
      json = undefined;
    }
  }
  return {
    ok: completed.status === 0,
    exitCode: completed.status ?? 1,
    stdout,
    stderr,
    json,
  };
}