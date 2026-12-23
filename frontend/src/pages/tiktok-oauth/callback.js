/**
 * TikTok Login Kit (Web): registered redirect on derfband.com → loopback for CLI PKCE.
 * TikTok Web apps reject localhost redirect URIs.
 */

export async function getServerSideProps({ req, res }) {
  const raw = req.url || "/tiktok-oauth/callback";
  const query = raw.includes("?") ? raw.slice(raw.indexOf("?")) : "";
  const loopback = process.env.TIKTOK_OAUTH_LOOPBACK || "https://127.0.0.1:8765/callback";
  res.writeHead(302, { Location: `${loopback}${query}` });
  res.end();
  return { props: {} };
}

export default function TikTokOAuthCallbackRedirect() {
  return null;
}