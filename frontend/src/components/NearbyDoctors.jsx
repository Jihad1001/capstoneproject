
import React, { useCallback, useEffect, useMemo, useState } from "react";

import {
  MapContainer,
  TileLayer,
  Marker,
  Popup,
  Circle,
  useMap,
} from "react-leaflet";

import L from "leaflet";
import "leaflet/dist/leaflet.css";

// OpenStreetMap Overpass API
const OVERPASS_URL = "https://overpass-api.de/api/interpreter";

// Default map location: Dhaka
const DEFAULT_LOCATION = {
  lat: 23.8103,
  lng: 90.4125,
};

// Categories
const TYPES = [
  { id: "all", label: "সব" },
  { id: "hospital", label: "হাসপাতাল" },
  { id: "clinic", label: "ক্লিনিক" },
  { id: "doctors", label: "ডাক্তারের চেম্বার" },
];

// Search radius
const RADII = [2000, 5000, 10000, 20000];

// Calculate distance between two coordinates
function distanceKm(lat1, lon1, lat2, lon2) {
  const rad = (value) => (value * Math.PI) / 180;

  const R = 6371;

  const dLat = rad(lat2 - lat1);
  const dLon = rad(lon2 - lon1);

  const a =
    Math.sin(dLat / 2) ** 2 +
    Math.cos(rad(lat1)) *
      Math.cos(rad(lat2)) *
      Math.sin(dLon / 2) ** 2;

  return 2 * R * Math.asin(Math.sqrt(a));
}

// Get current GPS location
function getPosition() {
  return new Promise((resolve, reject) => {
    if (!navigator.geolocation) {
      reject(new Error("GPS is not supported by this browser."));
      return;
    }

    navigator.geolocation.getCurrentPosition(
      resolve,
      reject,
      {
        enableHighAccuracy: true,
        timeout: 20000,
        maximumAge: 30000,
      }
    );
  });
}

// GPS error messages
function getErrorMessage(error) {
  if (error.message === "GPS is not supported by this browser.") {
    return "তোমার ব্রাউজার GPS সাপোর্ট করে না।";
  }

  if (error.code === 1) {
    return "লোকেশন ব্যবহারের অনুমতি দেওয়া হয়নি। Browser settings থেকে Location permission চালু করো।";
  }

  if (error.code === 2) {
    return "বর্তমান লোকেশন পাওয়া যায়নি। GPS চালু করে আবার চেষ্টা করো।";
  }

  if (error.code === 3) {
    return "লোকেশন পেতে সময় বেশি লাগছে। আবার চেষ্টা করো।";
  }

  return error.message || "তথ্য পাওয়া যায়নি। আবার চেষ্টা করো।";
}

// Get healthcare category from OSM tags
function getPlaceType(tags) {
  const amenity = tags.amenity;
  const healthcare = tags.healthcare;

  if (amenity === "hospital" || healthcare === "hospital") {
    return "হাসপাতাল";
  }

  if (
    amenity === "clinic" ||
    healthcare === "clinic"
  ) {
    return "ক্লিনিক";
  }

  if (
    amenity === "doctors" ||
    healthcare === "doctor"
  ) {
    return "ডাক্তারের চেম্বার";
  }

  return "স্বাস্থ্যসেবা কেন্দ্র";
}

// Check selected category
function matchesType(tags, type) {
  if (type === "all") return true;

  if (type === "hospital") {
    return (
      tags.amenity === "hospital" ||
      tags.healthcare === "hospital"
    );
  }

  if (type === "clinic") {
    return (
      tags.amenity === "clinic" ||
      tags.healthcare === "clinic"
    );
  }

  if (type === "doctors") {
    return (
      tags.amenity === "doctors" ||
      tags.healthcare === "doctor"
    );
  }

  return false;
}

// Convert Overpass data into application data
function normalizePlaces(elements, userLocation) {
  return elements
    .map((element) => {
      const lat = element.lat ?? element.center?.lat;
      const lon = element.lon ?? element.center?.lon;

      if (
        typeof lat !== "number" ||
        typeof lon !== "number"
      ) {
        return null;
      }

      const tags = element.tags || {};

      return {
        id: `${element.type}-${element.id}`,
        name: tags.name || tags["name:en"] || "নাম পাওয়া যায়নি",
        type: getPlaceType(tags),

        address: [
          tags["addr:street"],
          tags["addr:suburb"],
          tags["addr:city"],
        ]
          .filter(Boolean)
          .join(", "),

        phone: tags.phone || tags["contact:phone"] || "",

        hours: tags.opening_hours || "",

        lat,
        lon,

        mapUrl: `https://www.openstreetmap.org/?mlat=${lat}&mlon=${lon}#map=17/${lat}/${lon}`,

        km: distanceKm(
          userLocation.lat,
          userLocation.lng,
          lat,
          lon
        ),
      };
    })
    .filter(Boolean)
    .sort((a, b) => a.km - b.km);
}

// Search nearby healthcare facilities
async function searchNearbyPlaces(location, radius, type) {
  const selectors = {
    all: [
      'nwr["amenity"~"hospital|clinic|doctors"]',
      'nwr["healthcare"~"hospital|clinic|doctor"]',
    ],

    hospital: [
      'nwr["amenity"="hospital"]',
      'nwr["healthcare"="hospital"]',
    ],

    clinic: [
      'nwr["amenity"="clinic"]',
      'nwr["healthcare"="clinic"]',
    ],

    doctors: [
      'nwr["amenity"="doctors"]',
      'nwr["healthcare"="doctor"]',
    ],
  };

  const selectedSelectors = selectors[type] || selectors.all;

  const query = `
    [out:json][timeout:25];
    (
      ${selectedSelectors
        .map(
          (selector) =>
            `${selector}(around:${radius},${location.lat},${location.lng});`
        )
        .join("\n")}
    );
    out center tags;
  `;

  const response = await fetch(OVERPASS_URL, {
    method: "POST",
    headers: {
      "Content-Type": "application/x-www-form-urlencoded",
    },
    body: new URLSearchParams({ data: query }),
  });

  if (!response.ok) {
    throw new Error(
      "OpenStreetMap সার্ভার থেকে তথ্য পাওয়া যাচ্ছে না। পরে আবার চেষ্টা করো।"
    );
  }

  const data = await response.json();

  return normalizePlaces(data.elements || [], location);
}

// Custom map marker
const userIcon = L.divIcon({
  className: "",
  html: `
    <div style="
      width:18px;
      height:18px;
      background:#2563eb;
      border:3px solid white;
      border-radius:50%;
      box-shadow:0 1px 5px #555;
    "></div>
  `,
  iconSize: [18, 18],
  iconAnchor: [9, 9],
});

const placeIcon = L.divIcon({
  className: "",
  html: `
    <div style="
      width:25px;
      height:25px;
      background:#16a34a;
      border:3px solid white;
      border-radius:50% 50% 50% 0;
      transform:rotate(-45deg);
      box-shadow:0 1px 5px #555;
    "></div>
  `,
  iconSize: [25, 25],
  iconAnchor: [12, 25],
});

// Update map center when GPS location changes
function MapUpdater({ location }) {
  const map = useMap();

  useEffect(() => {
    if (location) {
      map.setView(
        [location.lat, location.lng],
        14
      );
    }
  }, [location, map]);

  return null;
}

export default function NearbyDoctors() {
  const [type, setType] = useState("all");

  const [radius, setRadius] = useState(5000);

  const [search, setSearch] = useState("");

  const [places, setPlaces] = useState([]);

  const [userLocation, setUserLocation] = useState(null);

  const [loading, setLoading] = useState(false);

  const [error, setError] = useState("");

  const [searched, setSearched] = useState(false);

  // Find nearby hospitals and clinics
  const findNearbyPlaces = useCallback(async () => {
    setLoading(true);
    setError("");
    setSearched(false);

    try {
      const position = await getPosition();

      const location = {
        lat: position.coords.latitude,
        lng: position.coords.longitude,
      };

      setUserLocation(location);

      const results = await searchNearbyPlaces(
        location,
        radius,
        type
      );

      setPlaces(results);
      setSearched(true);

      if (results.length === 0) {
        setError(
          "এই এলাকায় কোনো স্বাস্থ্যসেবা কেন্দ্র পাওয়া যায়নি। দূরত্ব বাড়িয়ে আবার চেষ্টা করো।"
        );
      }
    } catch (err) {
      setError(getErrorMessage(err));
    } finally {
      setLoading(false);
    }
  }, [type, radius]);

  // Filter results by name, type and address
  const shown = useMemo(() => {
    const query = search.trim().toLowerCase();

    return places.filter((place) => {
      return (
        !query ||
        place.name.toLowerCase().includes(query) ||
        place.type.toLowerCase().includes(query) ||
        place.address.toLowerCase().includes(query)
      );
    });
  }, [places, search]);

  const mapCenter = userLocation
    ? [userLocation.lat, userLocation.lng]
    : [DEFAULT_LOCATION.lat, DEFAULT_LOCATION.lng];

  return (
    <div className="mx-auto max-w-4xl p-4">

      {/* Heading */}
      <h1 className="text-2xl font-bold text-gray-800">
        কাছের ডাক্তার ও হাসপাতাল
      </h1>

      <p className="mt-2 text-sm text-gray-600">
        GPS ব্যবহার করে তোমার কাছের স্বাস্থ্যসেবা কেন্দ্র খুঁজে নাও।
      </p>

      {/* Emergency notice */}
      <div className="mt-4 rounded-lg border border-red-300 bg-red-50 p-3 text-sm text-red-800">
        জরুরি পরিস্থিতিতে বাংলাদেশের জাতীয় জরুরি সেবা{" "}
        <a href="tel:999" className="font-bold underline">
          999
        </a>{" "}
        নম্বরে যোগাযোগ করো।
      </div>

      {/* OpenStreetMap */}
      <div className="mt-5">
        <h2 className="mb-2 font-semibold text-gray-800">
          OpenStreetMap
        </h2>

        <MapContainer
          center={mapCenter}
          zoom={12}
          scrollWheelZoom={true}
          className="h-72 w-full overflow-hidden rounded-xl border z-0"
        >
          <TileLayer
            attribution='&copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a> contributors'
            url="https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png"
          />

          <MapUpdater location={userLocation} />

          {userLocation && (
            <>
              <Marker
                position={[
                  userLocation.lat,
                  userLocation.lng,
                ]}
                icon={userIcon}
              >
                <Popup>তোমার বর্তমান অবস্থান</Popup>
              </Marker>

              <Circle
                center={[
                  userLocation.lat,
                  userLocation.lng,
                ]}
                radius={radius}
                pathOptions={{
                  color: "#2563eb",
                  fillColor: "#3b82f6",
                  fillOpacity: 0.08,
                }}
              />
            </>
          )}

          {shown.map((place) => (
            <Marker
              key={place.id}
              position={[place.lat, place.lon]}
              icon={placeIcon}
            >
              <Popup>
                <strong>{place.name}</strong>
                <br />
                {place.type}
                <br />
                {place.km.toFixed(1)} কিমি দূরে
              </Popup>
            </Marker>
          ))}
        </MapContainer>

        {!userLocation && (
          <p className="mt-2 text-xs text-gray-500">
            GPS চালু করলে তোমার বর্তমান অবস্থান Map-এ দেখা যাবে।
          </p>
        )}
      </div>

      {/* Category filter */}
      <div className="mt-5 flex flex-wrap gap-2">
        {TYPES.map((item) => (
          <button
            key={item.id}
            onClick={() => setType(item.id)}
            className={`rounded-full border px-4 py-2 text-sm ${
              type === item.id
                ? "border-blue-600 bg-blue-600 text-white"
                : "border-gray-300 bg-white text-gray-700"
            }`}
          >
            {item.label}
          </button>
        ))}
      </div>

      {/* Radius and search button */}
      <div className="mt-4 flex flex-wrap items-center gap-3">

        <select
          value={radius}
          onChange={(event) =>
            setRadius(Number(event.target.value))
          }
          className="rounded-lg border px-3 py-2 text-sm"
        >
          {RADII.map((value) => (
            <option key={value} value={value}>
              {value / 1000} কিমি এর মধ্যে
            </option>
          ))}
        </select>

        <button
          onClick={findNearbyPlaces}
          disabled={loading}
          className="rounded-lg bg-blue-600 px-5 py-2 text-sm font-semibold text-white hover:bg-blue-700 disabled:cursor-not-allowed disabled:opacity-50"
        >
          {loading
            ? "খোঁজা হচ্ছে..."
            : "আমার কাছের হাসপাতাল খুঁজো"}
        </button>
      </div>

      {/* Error */}
      {error && (
        <p className="mt-4 rounded-lg bg-red-50 p-3 text-sm text-red-700">
          {error}
        </p>
      )}

      {/* Current location */}
      {userLocation && (
        <p className="mt-3 text-xs text-gray-500">
          GPS লোকেশন পাওয়া গেছে। ফলাফল তোমার বর্তমান অবস্থান থেকে
          দূরত্ব অনুযায়ী সাজানো হয়েছে।
        </p>
      )}

      {/* Search input */}
      {searched && (
        <input
          value={search}
          onChange={(event) =>
            setSearch(event.target.value)
          }
          placeholder="নাম বা ঠিকানা দিয়ে খুঁজুন..."
          className="mt-5 w-full rounded-lg border px-4 py-3 text-sm outline-none focus:border-blue-500"
        />
      )}

      {/* Results */}
      {searched && (
        <h2 className="mt-5 text-lg font-bold text-gray-800">
          কাছের স্বাস্থ্যসেবা কেন্দ্র ({shown.length})
        </h2>
      )}

      <div className="mt-3 space-y-3">
        {shown.map((place) => (
          <div
            key={place.id}
            className="rounded-xl border bg-white p-4 shadow-sm"
          >
            <div className="flex flex-wrap items-start justify-between gap-2">

              <div>
                <h3 className="font-semibold text-gray-800">
                  {place.name}
                </h3>

                <p className="mt-1 text-sm text-blue-600">
                  {place.type}
                </p>
              </div>

              <span className="rounded-full bg-blue-50 px-3 py-1 text-sm font-semibold text-blue-700">
                {place.km.toFixed(1)} কিমি
              </span>
            </div>

            {place.address && (
              <p className="mt-2 text-sm text-gray-600">
                {place.address}
              </p>
            )}

            {place.phone && (
              <p className="mt-2 text-sm text-gray-600">
                ফোন: {place.phone}
              </p>
            )}

            {place.hours && (
              <p className="mt-2 text-sm text-gray-600">
                খোলার সময়: {place.hours}
              </p>
            )}

            <div className="mt-4 flex flex-wrap gap-4 text-sm">
              <a
                href={`https://www.openstreetmap.org/directions?engine=fossgis_osrm_car&route=${userLocation?.lat ?? place.lat}%2C${userLocation?.lng ?? place.lon}%3B${place.lat}%2C${place.lon}`}
                target="_blank"
                rel="noopener noreferrer"
                className="font-medium text-blue-600 underline"
              >
                রাস্তা দেখুন
              </a>

              <a
                href={place.mapUrl}
                target="_blank"
                rel="noopener noreferrer"
                className="font-medium text-green-600 underline"
              >
                OpenStreetMap-এ খুলুন
              </a>

              {place.phone && (
                <a
                  href={`tel:${place.phone.replace(/[^\d+]/g, "")}`}
                  className="font-medium text-green-600 underline"
                >
                  ফোন করুন
                </a>
              )}
            </div>
          </div>
        ))}
      </div>

      {/* Disclaimer */}
      <div className="mt-6 rounded-lg border-l-4 border-amber-500 bg-amber-50 p-4">

        <h3 className="font-semibold text-amber-900">
          প্রয়োজনীয় তথ্য ও সতর্কতা
        </h3>

        <p className="mt-2 text-sm leading-relaxed text-amber-800">
          তথ্য OpenStreetMap থেকে সংগ্রহ করা হয়।
          সব হাসপাতাল বা ডাক্তারের তথ্য Map-এ নাও থাকতে পারে।
          যাওয়ার আগে প্রতিষ্ঠানের তথ্য যাচাই করে নাও।
        </p>

        <p className="mt-2 text-xs italic text-amber-700">
          এই তথ্য কোনো চিকিৎসকের সরাসরি পরামর্শের বিকল্প নয়।
        </p>
      </div>
    </div>
  );
}
