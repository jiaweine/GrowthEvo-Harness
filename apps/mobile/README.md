# GrowthEvo Mobile

Expo / React Native companion for the GrowthEvo Growth OS.

The mobile surface includes Customer 360, executive KPI checks, campaign health and evidence-aware approvals. Customer 360 uses the same directory, profile, feature and revision-aware write contracts as Web. Deep journey authoring, identity binding, policy debugging and trace inspection remain desktop-first.

## Compatibility contract

The mobile app intentionally stays on the Expo SDK 57 compatibility line: React 19.2.x, React Native 0.86.x and TypeScript 6.x. Patch updates inside those supported lines are welcome; crossing to a newer React, React Native or TypeScript line must happen together with an intentional Expo SDK migration and the repository's native/mobile validation, rather than as an isolated dependency bump.

GrowthEvo keeps a single product identity. The application manifest and lockfile root package therefore remain `1.0.0`; dependency package versions remain ordinary technical metadata and are not GrowthEvo product generations.

## Run

Start the API first from the repository root:

```bash
pip install -e '.[web]'
growthevo-web --host 0.0.0.0
```

Then, for local development:

```bash
cd apps/mobile
npm ci
EXPO_PUBLIC_GROWTHEVO_API=http://YOUR-LAN-IP:8765 npm start
```

Cleartext HTTP is accepted only by React Native development builds (`__DEV__`). Production builds require `EXPO_PUBLIC_GROWTHEVO_API` to be configured and to use HTTPS; a missing endpoint or a production `http://` endpoint fails closed rather than silently using the simulator fallback.

Approval mutations call the same stable `/api/approvals/*` contract as the web client, so auth/RBAC/audit adapters can be added once at the API boundary.


## Customer 360 · same workspace on Web and mobile

Configure the same API origin on both clients. With the same verified identity (issuer and subject), the API returns the same scoped customer records. Mobile supports directory search, origin/consent filters, paging, all seven profile sections, daily activity and recorded RFM features, typed attribute edits and consent changes. Reopening or refreshing reads the server; foreground refresh pauses while an editor is active. Revision conflicts require a fresh read rather than silently overwriting desktop edits.

In explicit `GROWTHEVO_MODE=demo`, both clients read the synthetic-only Customer 360 preview contract, without PostgreSQL. No business mutations are allowed and no demo record is substituted for failed live requests. Static Pages builds include a generated read-only snapshot from the same seed/domain functions; separate demo deployments are separate snapshots, not shared business databases.

For authenticated HTTPS APIs, the mobile connection control can accept an externally issued short-lived access token. It is held in memory only, attached to the configured API, and cleared on identity changes; the server still validates the identity. A full native OIDC sign-in/refresh flow is not implemented yet. Local unauthenticated development shares the local-development scope and must not be exposed publicly. Refresh or foreground reload gives server-consistent records; this is not a push-based realtime sync protocol.
