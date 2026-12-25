#!/usr/bin/env node
import { pathToFileURL } from "node:url";
import { spawn } from "node:child_process";
import { existsSync } from "node:fs";
import { homedir } from "node:os";
import { join } from "node:path";
import { execSync } from "node:child_process";

function resolveIgPkg() {
  if (process.env.INSTAGRAM_MCP_AI_ROOT) {
    return process.env.INSTAGRAM_MCP_AI_ROOT;
  }
  try {
    const found = execSync(
      `find "${join(homedir(), ".npm/_npx")}" -type d -name instagram-mcp-ai 2>/dev/null | head -1`,
      { encoding: "utf8" },
    ).trim();
    if (found && existsSync(found)) return found;
  } catch {
    /* ignore */
  }
  throw new Error(
    "instagram-mcp-ai not in npx cache; run: npx -y instagram-mcp-ai@0.8.0 login --help",
  );
}

const pkgRoot = resolveIgPkg();
const { runLogin } = await import(
  pathToFileURL(join(pkgRoot, "dist/src/cli/login.js")).href
);

const configId =
  process.env.META_FB_LOGIN_CONFIG_ID ||
  process.env.IG_FB_LOGIN_CONFIG_ID ||
  "1529304759060983";
const redirectUri =
  process.env.IG_OAUTH_REDIRECT_URI || "http://127.0.0.1:8723/callback";

await runLogin(
  ["--path", "fb", "--redirect-uri", redirectUri, ...process.argv.slice(2)],
  {
    async openUrl(authorizeUrl) {
      const parsed = new URL(authorizeUrl);
      const unified = new URL("https://www.facebook.com/dialog/oauth");
      unified.searchParams.set(
        "client_id",
        parsed.searchParams.get("client_id") ?? "",
      );
      unified.searchParams.set("config_id", configId);
      unified.searchParams.set(
        "redirect_uri",
        parsed.searchParams.get("redirect_uri") ?? redirectUri,
      );
      unified.searchParams.set("response_type", "code");
      unified.searchParams.set("state", parsed.searchParams.get("state") ?? "");
      const scope = parsed.searchParams.get("scope");
      if (scope) {
        unified.searchParams.set("scope", scope);
      }
      unified.searchParams.set("display", "popup");
      unified.searchParams.set("prompt", "login");
      spawn("open", ["-g", unified.toString()], { stdio: "ignore" });
    },
  },
);