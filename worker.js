// Optional: a tiny Cloudflare Worker that lets Tiny Brisbane read Translink's live
// vehicle positions directly, every few seconds, instead of the 5-minute snapshot.
//
// 1. Sign in at dash.cloudflare.com (the free plan is enough) and create a Worker.
// 2. Replace its code with this file and deploy.
// 3. Open the app once with ?proxy=<your worker address>, for example
//    https://ljowen.github.io/Tiny-Brisbane-/?proxy=https://tiny-brisbane.yourname.workers.dev
//    The address is remembered on that device. Use ?proxy=off to forget it.
const FEEDS = ["Ferry", "Rail", "Bus"];
const CORS = { "access-control-allow-origin": "*", "cache-control": "public, max-age=10" };
export default {
  async fetch(request) {
    const feed = new URL(request.url).searchParams.get("feed");
    if (feed === "Planes") {
      // Aircraft within 25 nautical miles of Brisbane Airport, from the open adsb.lol network (ODbL).
      const upstream = await fetch("https://api.adsb.lol/v2/point/-27.384/153.118/25", { cf: { cacheTtl: 10, cacheEverything: true } });
      return new Response(upstream.body, { status: upstream.status, headers: { "content-type": "application/json", ...CORS } });
    }
    if (!FEEDS.includes(feed)) return new Response("Use ?feed=Ferry, Rail, Bus or Planes", { status: 400 });
    const upstream = await fetch("https://gtfsrt.api.translink.com.au/api/realtime/SEQ/VehiclePositions/" + feed,
                                 { cf: { cacheTtl: 10, cacheEverything: true } });
    return new Response(upstream.body, { status: upstream.status, headers: { "content-type": "application/x-protobuf", ...CORS } });
  },
};
