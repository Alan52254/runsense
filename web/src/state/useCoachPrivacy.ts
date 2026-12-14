import { useEffect, useState } from "react";
import { apiConfigured, getProviderHealth } from "../data/apiClient.ts";
import { coachPrivacyFromHealth, type CoachPrivacy } from "../lib/coachPrivacy.ts";

// one probe per page load: where the model runs does not change mid-session
let cached: Promise<CoachPrivacy> | null = null;

function probe(): Promise<CoachPrivacy> {
  cached ??= getProviderHealth()
    .then(coachPrivacyFromHealth)
    .catch((): CoachPrivacy => ({ kind: "unknown" }));
  return cached;
}

export function useCoachPrivacy(): CoachPrivacy {
  const [privacy, setPrivacy] = useState<CoachPrivacy>(
    apiConfigured ? { kind: "checking" } : { kind: "offline-demo" },
  );
  useEffect(() => {
    if (!apiConfigured) return;
    let live = true;
    void probe().then((next) => {
      if (live) setPrivacy(next);
    });
    return () => {
      live = false;
    };
  }, []);
  return privacy;
}
