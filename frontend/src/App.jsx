import { useEffect, useState } from "react";
import { getDistricts, getDomains, processQuery } from "./api";

import AuthProfile from "./components/AuthProfile.jsx";
import DomainDashboard from "./components/DomainDashboard.jsx";
import QueryScreen from "./components/QueryScreen.jsx";
import ProgressModal from "./components/ProgressModal.jsx";
import ResultView from "./components/ResultView.jsx";
import NearbyDoctors from "./components/NearbyDoctors.jsx";

export default function App() {
  const [districts, setDistricts] = useState([]);
  const [domains, setDomains] = useState([]);

  // Safe JSON Parsing from localStorage
  const [profile, setProfile] = useState(() => {
    try {
      const saved = localStorage.getItem("sj_profile");
      return saved ? JSON.parse(saved) : null;
    } catch {
      return null;
    }
  });

  const [domain, setDomain] = useState(null);
  const [result, setResult] = useState(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState("");

  // Nearby doctors page state
  const [showNearbyDoctors, setShowNearbyDoctors] = useState(false);

  useEffect(() => {
    let isMounted = true;
    Promise.all([getDistricts(), getDomains()])
      .then(([d, dm]) => {
        if (isMounted) {
          setDistricts(d || []);
          setDomains(dm || []);
        }
      })
      .catch(() => {
        if (isMounted) {
          setError(
            "Backend চালু নেই। আগে backend চালু করুন (uvicorn main:app --reload)।"
          );
        }
      });

    return () => {
      isMounted = false;
    };
  }, []);

  const saveProfile = (p) => {
    try {
      localStorage.setItem("sj_profile", JSON.stringify(p));
    } catch (e) {
      console.error("Failed to save profile:", e);
    }
    setProfile(p);
  };

  const logout = () => {
    localStorage.removeItem("sj_profile");
    setProfile(null);
    setDomain(null);
    setResult(null);
    setShowNearbyDoctors(false);
  };

  const submit = async (payload) => {
    setLoading(true);
    setError("");

    try {
      const res = await processQuery(payload);
      setResult(res);
    } catch (e) {
      setError(e.message || "একটি ত্রুটি ঘটেছে। আবার চেষ্টা করুন।");
    } finally {
      setLoading(false);
    }
  };

  if (error && !districts.length) {
    return (
      <div className="flex min-h-screen items-center justify-center p-6 text-center">
        <p className="rounded-xl bg-red-50 p-6 text-red-600 shadow-sm border border-red-200">
          {error}
        </p>
      </div>
    );
  }

  if (!districts.length) {
    return (
      <div className="flex min-h-screen items-center justify-center p-6">
        <p className="text-gray-500 font-medium animate-pulse">লোড হচ্ছে...</p>
      </div>
    );
  }

  if (!profile) {
    return <AuthProfile districts={districts} onDone={saveProfile} />;
  }

  // Nearby doctors view
  if (showNearbyDoctors) {
    return (
      <div className="min-h-screen bg-gray-50">
        <div className="max-w-4xl mx-auto p-4">
          <button
            onClick={() => setShowNearbyDoctors(false)}
            className="mb-4 rounded-lg bg-green-600 px-4 py-2 font-semibold text-white hover:bg-green-700 transition shadow"
          >
            ← ফিরে যান
          </button>

          <NearbyDoctors />
        </div>
      </div>
    );
  }

  return (
    <div className="min-h-screen bg-gray-50">
      {loading && <ProgressModal />}

      {error && (
        <div className="bg-red-100 border-b border-red-200 p-3 text-center text-red-700 font-medium">
          {error}
        </div>
      )}

      {result ? (
        <ResultView result={result} onBack={() => setResult(null)} />
      ) : domain ? (
        <QueryScreen
          domain={domain}
          districts={districts}
          profile={profile}
          onSubmit={submit}
          onBack={() => setDomain(null)}
        />
      ) : (
        <DomainDashboard
          domains={domains}
          profile={profile}
          onPick={setDomain}
          onLogout={logout}
          onShowNearbyDoctors={() => setShowNearbyDoctors(true)}
        />
      )}
    </div>
  );
} 