const api = process.env.ASTROLABS_API_URL || "http://127.0.0.1:8000";
export default {
  experimental: { proxyTimeout: 600_000 },
  async rewrites() {
    return [{ source: "/api/v1/:path*", destination: api + "/api/v1/:path*" }];
  },
};
