import type { NextConfig } from "next";

function normalizeBackendOrigin(rawValue: string | undefined): string | null {
  const trimmed = rawValue?.trim();
  if (!trimmed) {
    return null;
  }
  const normalized = trimmed.replace(/\/+$/, "").replace(/\/api\/v1$/i, "");
  if (!/^https?:\/\//i.test(normalized)) {
    throw new Error(
      `Invalid BACKEND_INTERNAL_URL "${trimmed}". Expected an absolute http:// or https:// URL.`
    );
  }
  return normalized;
}

const isVercel = Boolean(process.env.VERCEL);
const configuredBackendOrigin = normalizeBackendOrigin(process.env.BACKEND_INTERNAL_URL);
const backendInternalUrl =
  configuredBackendOrigin ?? (isVercel ? null : "http://127.0.0.1:8000");

if (isVercel && !configuredBackendOrigin) {
  console.warn(
    "[SkillProof] BACKEND_INTERNAL_URL is not set. /api/v1/* proxy rewrites are disabled until BACKEND_INTERNAL_URL is configured and the deployment is rebuilt."
  );
}

const isDev = process.env.NODE_ENV !== "production";

const cspDirectives = [
  "default-src 'self'",
  `script-src 'self' 'unsafe-inline'${isDev ? " 'unsafe-eval'" : ""}`,
  "style-src 'self' 'unsafe-inline'",
  "img-src 'self' data: blob:",
  "font-src 'self' data:",
  "connect-src 'self'",
  "frame-ancestors 'none'",
  "base-uri 'self'",
  "form-action 'self'",
].join("; ");

const nextConfig: NextConfig = {
  poweredByHeader: false,
  async redirects() {
    return [
      { source: "/auth", destination: "/auth/login", permanent: false },
      { source: "/login", destination: "/auth/login", permanent: false },
      { source: "/signin", destination: "/auth/login", permanent: false },
      { source: "/register", destination: "/auth/register", permanent: false },
      { source: "/signup", destination: "/auth/register", permanent: false },
      { source: "/forgot-password", destination: "/auth/forgot-password", permanent: false },
      { source: "/reset-password", destination: "/auth/reset-password", permanent: false },
      { source: "/verify-email", destination: "/auth/verify-email", permanent: false },
      { source: "/credentials", destination: "/passport", permanent: false },
      { source: "/identity", destination: "/profile", permanent: false },
      { source: "/mentor/reviews", destination: "/mentor", permanent: false },
      { source: "/recruiter/jobs", destination: "/recruiter", permanent: false },
    ];
  },
  async rewrites() {
    if (!backendInternalUrl) {
      return [];
    }
    return [
      {
        source: "/api/v1/:path*",
        destination: `${backendInternalUrl}/api/v1/:path*`,
      },
    ];
  },
  async headers() {
    return [
      {
        source: "/(.*)",
        headers: [
          { key: "X-Content-Type-Options", value: "nosniff" },
          { key: "X-Frame-Options", value: "DENY" },
          { key: "Referrer-Policy", value: "strict-origin-when-cross-origin" },
          { key: "Permissions-Policy", value: "camera=(), microphone=(), geolocation=()" },
          { key: "Content-Security-Policy", value: cspDirectives },
        ],
      },
    ];
  },
};

export default nextConfig;
