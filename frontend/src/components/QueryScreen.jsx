import { useRef, useState, useEffect } from "react";
import { transcribe } from "../api";
import NearbyDoctors from "./NearbyDoctors.jsx";

export default function QueryScreen({ domain, districts = [], profile = {}, onSubmit, onBack }) {
  const [text, setText] = useState("");
  const [district, setDistrict] = useState(profile?.district || "");
  const [image, setImage] = useState(null);
  const [imagePreview, setImagePreview] = useState(null);
  const [documentFile, setDocumentFile] = useState(null);
  const [recording, setRecording] = useState(false);
  const [audioUrl, setAudioUrl] = useState(null);
  const [recordTime, setRecordTime] = useState(0);
  const [msg, setMsg] = useState("");
  const [listening, setListening] = useState(false);
  const [isDragging, setIsDragging] = useState(false);

  const recRef = useRef(null);
  const chunks = useRef([]);
  const srRef = useRef(null);
  const timerRef = useRef(null);

  // Recording Timer
  useEffect(() => {
    if (recording) {
      timerRef.current = setInterval(() => {
        setRecordTime((prev) => prev + 1);
      }, 1000);
    } else {
      clearInterval(timerRef.current);
      setRecordTime(0);
    }
    return () => clearInterval(timerRef.current);
  }, [recording]);

  // Image Preview Generator
  const handleImageChange = (file) => {
    if (file) {
      setImage(file);
      setImagePreview(URL.createObjectURL(file));
    }
  };

  const removeImage = () => {
    setImage(null);
    setImagePreview(null);
  };

  // Drag & Drop Handlers
  const handleDragOver = (e) => {
    e.preventDefault();
    setIsDragging(true);
  };

  const handleDragLeave = () => {
    setIsDragging(false);
  };

  const handleDrop = (e) => {
    e.preventDefault();
    setIsDragging(false);
    const files = Array.from(e.dataTransfer.files);
    if (files.length > 0) {
      const file = files[0];
      if (file.type.startsWith("image/")) {
        handleImageChange(file);
      } else if (file.type.includes("pdf") || file.name.endsWith(".doc") || file.name.endsWith(".docx")) {
        setDocumentFile(file);
      }
    }
  };

  // Whisper Audio Recording
  const startStop = async () => {
    if (recording) {
      recRef.current?.stop();
      return;
    }
    try {
      const stream = await navigator.mediaDevices.getUserMedia({
        audio: { echoCancellation: true, noiseSuppression: true, autoGainControl: true, channelCount: 1 }
      });
      const rec = new MediaRecorder(stream, { audioBitsPerSecond: 128000 });
      chunks.current = [];

      rec.ondataavailable = (e) => {
        if (e.data.size > 0) chunks.current.push(e.data);
      };

      rec.onstop = async () => {
        stream.getTracks().forEach((t) => t.stop());
        setRecording(false);
        setMsg("ভয়েস প্রসেসিং হচ্ছে...");

        const blob = new Blob(chunks.current, { type: "audio/webm" });
        setAudioUrl(URL.createObjectURL(blob));

        try {
          const r = await transcribe(blob);
          setText((p) => (p ? `${p} ${r.text}` : r.text).trim());
          setMsg("লেখা ঠিক আছে কিনা দেখে নিন, তারপর জমা দিন।");
        } catch (e) {
          setMsg(e.message || "ভয়েস প্রসেস করতে ব্যর্থ হয়েছে।");
        }
      };

      rec.start();
      recRef.current = rec;
      setRecording(true);
      setMsg("রেকর্ড হচ্ছে... থামাতে আবার চাপ দিন");
    } catch {
      setMsg("মাইক্রোফোন ব্যবহারের অনুমতি দিন।");
    }
  };

  // Live Speech Recognition (Chrome)
  const liveVoice = () => {
    const SR = window.SpeechRecognition || window.webkitSpeechRecognition;
    if (!SR) return setMsg("এই ব্রাউজারে লাইভ ভয়েস নেই। Google Chrome ব্যবহার করুন।");

    if (listening) {
      srRef.current?.stop();
      setListening(false);
      return;
    }

    const sr = new SR();
    sr.lang = "bn-BD";
    sr.interimResults = false;

    sr.onstart = () => {
      setListening(true);
      setMsg("শুনছি... এখন বলুন");
    };

    sr.onresult = (e) => {
      const t = e.results[0][0].transcript;
      setText((p) => (p ? `${p} ${t}` : t).trim());
      setMsg("লেখা ঠিক আছে কিনা দেখে নিন।");
    };

    sr.onerror = (e) => {
      setListening(false);
      setMsg(`ভয়েস সমস্যা: ${e.error}`);
    };

    sr.onend = () => setListening(false);

    srRef.current = sr;
    sr.start();
  };

  const formatTimer = (seconds) => {
    const mins = Math.floor(seconds / 60);
    const secs = seconds % 60;
    return `${mins.toString().padStart(2, "0")}:${secs.toString().padStart(2, "0")}`;
  };

  const isFormValid = text.trim() || image || documentFile || audioUrl;

  const submit = () => {
    if (!isFormValid) return setMsg("ইনপুট অথবা অন্তত একটি ফাইল আপলোড করুন।");

    onSubmit({
      domain: domain.id,
      query_text: text.trim(),
      district,
      media_file: image,
      document_file: documentFile
    });
  };

  return (
    <div className="max-w-2xl mx-auto p-5 bg-white rounded-2xl shadow-lg border border-gray-100">
      <button onClick={onBack} className="text-sm font-semibold text-green-700 mb-4 hover:underline flex items-center gap-1">
        ← ফিরে যান
      </button>

      <div className="flex items-center justify-between mb-4">
        <h2 className="text-2xl font-bold flex items-center gap-2">
          <span>{domain.icon}</span> <span>{domain.name_bn}</span>
        </h2>
        
        {/* District Selector */}
        <select 
          className="border border-gray-300 rounded-lg px-3 py-1.5 text-sm bg-gray-50 focus:ring-2 focus:ring-green-500" 
          value={district} 
          onChange={(e) => setDistrict(e.target.value)}
        >
          {districts.map((d) => (
            <option key={d.en} value={d.en}>{d.bn}</option>
          ))}
        </select>
      </div>

      {/* Drag & Drop Input Container */}
      <div 
        onDragOver={handleDragOver}
        onDragLeave={handleDragLeave}
        onDrop={handleDrop}
        className={`relative border-2 border-dashed rounded-xl transition ${
          isDragging ? "border-green-500 bg-green-50" : "border-gray-200 bg-white"
        }`}
      >
        <textarea 
          rows={4} 
          className="w-full bg-transparent p-4 focus:outline-none resize-none" 
          placeholder="আপনার প্রশ্ন লিখুন অথবা ছবি/পিডিএফ ড্র্যাগ করে এখানে ছেড়ে দিন..." 
          value={text} 
          onChange={(e) => setText(e.target.value)} 
        />
        <div className="text-right px-3 pb-2 text-xs text-gray-400">
          {text.length} ক্যারেক্টার
        </div>
      </div>

      {/* Hints */}
      {domain.hints?.length > 0 && (
        <div className="flex flex-wrap gap-2 my-3">
          {domain.hints.map((h) => (
            <button 
              key={h} 
              onClick={() => setText((prev) => (prev ? `${prev} ${h}` : h))} 
              className="text-xs bg-green-50 text-green-700 border border-green-200 rounded-full px-3 py-1 hover:bg-green-100 transition"
            >
              + {h}
            </button>
          ))}
        </div>
      )}

      {/* Media Previews */}
      {(imagePreview || documentFile || audioUrl) && (
        <div className="my-3 p-3 bg-gray-50 rounded-xl border flex flex-wrap gap-3 items-center">
          {imagePreview && (
            <div className="relative group">
              <img src={imagePreview} alt="Uploaded" className="w-16 h-16 object-cover rounded-lg border shadow-sm" />
              <button onClick={removeImage} className="absolute -top-2 -right-2 bg-red-600 text-white rounded-full w-5 h-5 flex items-center justify-center text-xs">✕</button>
            </div>
          )}

          {documentFile && (
            <div className="flex items-center gap-2 bg-white px-3 py-2 rounded-lg border text-xs shadow-sm">
              📄 <span className="font-medium truncate max-w-[120px]">{documentFile.name}</span>
              <button onClick={() => setDocumentFile(null)} className="text-red-500 font-bold ml-1">✕</button>
            </div>
          )}

          {audioUrl && (
            <div className="flex items-center gap-2">
              <audio controls src={audioUrl} className="h-8 w-48" />
              <button onClick={() => setAudioUrl(null)} className="text-xs text-red-500 hover:underline">মুছুন</button>
            </div>
          )}
        </div>
      )}

      {/* Controls Bar */}
      <div className="flex flex-wrap gap-2 items-center my-4">
        <button 
          onClick={liveVoice} 
          className={`rounded-full px-4 py-2 text-white text-xs font-semibold transition ${
            listening ? "bg-red-600 animate-pulse" : "bg-blue-600 hover:bg-blue-700"
          }`}
        >
          🗣 {listening ? "শুনছি..." : "লাইভ ভয়েস"}
        </button>

        <button 
          onClick={startStop} 
          className={`rounded-full px-4 py-2 text-white text-xs font-semibold transition flex items-center gap-1 ${
            recording ? "bg-red-600 animate-pulse" : "bg-green-600 hover:bg-green-700"
          }`}
        >
          🎤 {recording ? `থামান (${formatTimer(recordTime)})` : "রেকর্ড (Whisper)"}
        </button>

        <label className="cursor-pointer bg-gray-100 hover:bg-gray-200 border rounded-full px-3 py-2 text-xs text-gray-700 transition">
          🖼️ ছবি দিন
          <input type="file" accept="image/*" hidden onChange={(e) => handleImageChange(e.target.files[0])} />
        </label>

        <label className="cursor-pointer bg-gray-100 hover:bg-gray-200 border rounded-full px-3 py-2 text-xs text-gray-700 transition">
          📁 পিডিএফ / নথি
          <input type="file" accept=".pdf,.doc,.docx,.txt" hidden onChange={(e) => setDocumentFile(e.target.files[0] || null)} />
        </label>
      </div>

      {/* Messages */}
      {msg && <p className="text-xs text-amber-700 mb-3 font-medium bg-amber-50 p-2.5 rounded-lg border border-amber-200">{msg}</p>}

      {/* Health Domain Specific: Nearby Doctors Map Component */}
      {domain.id === "health" && (
        <div className="my-4 border-t pt-4">
          <NearbyDoctors />
        </div>
      )}

      {/* Submit Button */}
      <button 
        onClick={submit} 
        disabled={!isFormValid}
        className={`w-full text-white rounded-xl p-3.5 font-bold transition shadow-md mt-2 ${
          isFormValid ? "bg-green-600 hover:bg-green-700 cursor-pointer" : "bg-gray-300 cursor-not-allowed"
        }`}
      >
        যাচাই করে উত্তর দিন
      </button>
    </div>
  );
} 