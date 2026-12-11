import React, { useState, useEffect, useRef } from 'react';
import { 
  FolderOpen, 
  Search, 
  Save, 
  RefreshCw, 
  Music, 
  FileAudio, 
  FileText, 
  Image as ImageIcon, 
  Check, 
  AlertTriangle, 
  Play, 
  Pause,
  Square,
  SkipBack,
  SkipForward,
  Volume2,
  VolumeX,
  X,
  CheckCircle2,
  Circle,
  Sliders,
  FolderCog,
  Settings, 
  Sparkles, 
  ArrowRight,
  TrendingUp,
  Cpu,
  Trash2,
  ArrowUp,
  ArrowDown
} from 'lucide-react';

const API_BASE = import.meta.env.DEV ? 'http://localhost:8000/api' : '/api';

export default function App() {
  const [activeTab, setActiveTab] = useState('organizer');
  const [scanPath, setScanPath] = useState('');
  const [files, setFiles] = useState([]);
  const [selectedFile, setSelectedFile] = useState(null);
  const [isScanning, setIsScanning] = useState(false);
  const [isIdentifying, setIsIdentifying] = useState(false);
  const [isSaving, setIsSaving] = useState(false);
  
  // Tag editor forms
  const [editedMeta, setEditedMeta] = useState(null);
  const [manualSearchQuery, setManualSearchQuery] = useState('');
  const [lyricsTab, setLyricsTab] = useState('plain');
  const [statusMessage, setStatusMessage] = useState({ type: '', text: '' });

  // In-App Audio Player State
  const audioRef = useRef(null);
  const [playingFile, setPlayingFile] = useState(null);
  const [isPlaying, setIsPlaying] = useState(false);
  const [audioCurrentTime, setAudioCurrentTime] = useState(0);
  const [audioDuration, setAudioDuration] = useState(0);
  const [audioVolume, setAudioVolume] = useState(0.85);
  const [isMuted, setIsMuted] = useState(false);
  const [audioError, setAudioError] = useState('');

  const formatTime = (sec) => {
    if (!Number.isFinite(sec) || sec <= 0) return '0:00';
    const total = Math.floor(sec);
    const m = Math.floor(total / 60);
    const s = total % 60;
    return `${m}:${s.toString().padStart(2, '0')}`;
  };

  const stopAudioPlayer = () => {
    const audio = audioRef.current;
    if (audio) {
      audio.pause();
      audio.removeAttribute('src');
      audio.load();
    }
    setPlayingFile(null);
    setIsPlaying(false);
    setAudioCurrentTime(0);
    setAudioDuration(0);
    setAudioError('');
  };

  const togglePlayPause = async () => {
    const audio = audioRef.current;
    if (!audio || !playingFile) return;
    if (audio.paused) {
      try {
        await audio.play();
      } catch (err) {
        if (err.name !== 'AbortError') {
          setAudioError('Playback failed for this format');
          console.error('Audio play error:', err);
        }
      }
    } else {
      audio.pause();
    }
  };

  const playTrack = async (file) => {
    if (!file) return;
    const audio = audioRef.current;
    if (!audio) return;

    if (playingFile?.file_path === file.file_path) {
      await togglePlayPause();
      return;
    }

    setPlayingFile(file);
    setAudioCurrentTime(0);
    setAudioDuration(0);
    setAudioError('');
    audio.src = `${API_BASE}/audio?path=${encodeURIComponent(file.file_path)}`;
    audio.volume = isMuted ? 0 : audioVolume;
    try {
      await audio.play();
    } catch (err) {
      if (err.name !== 'AbortError') {
        setAudioError('Playback failed for this format');
        console.error('Audio play error:', err);
      }
    }
  };

  const playAdjacentTrack = (delta) => {
    if (!playingFile || files.length === 0) return;
    const idx = files.findIndex(f => f.file_path === playingFile.file_path);
    if (idx === -1) return;
    const nextIdx = idx + delta;
    if (nextIdx >= 0 && nextIdx < files.length) {
      playTrack(files[nextIdx]);
    }
  };

  const handleSeek = (e) => {
    const nextTime = parseFloat(e.target.value);
    const audio = audioRef.current;
    if (audio && Number.isFinite(nextTime)) {
      audio.currentTime = nextTime;
      setAudioCurrentTime(nextTime);
    }
  };

  const handleVolumeChange = (e) => {
    const val = parseFloat(e.target.value);
    setAudioVolume(val);
    if (val > 0 && isMuted) setIsMuted(false);
    if (audioRef.current) {
      audioRef.current.volume = val;
    }
  };

  const toggleMute = () => {
    const nextMuted = !isMuted;
    setIsMuted(nextMuted);
    if (audioRef.current) {
      audioRef.current.volume = nextMuted ? 0 : audioVolume;
    }
  };
  
  // Organization Options
  const [customOutDir, setCustomOutDir] = useState('');

  // Diff Modal
  const [showDiffModal, setShowDiffModal] = useState(false);
  const [originalMeta, setOriginalMeta] = useState(null);
  const [proposedMeta, setProposedMeta] = useState(null);

  // Transcoder State
  const [selectedTranscodeFiles, setSelectedTranscodeFiles] = useState([]);
  const [targetFormat, setTargetFormat] = useState('mp3');
  const [targetBitrate, setTargetBitrate] = useState('320k');
  const [deleteSource, setDeleteSource] = useState(false);
  const [transcodeProgress, setTranscodeProgress] = useState({});

  // Gemini State
  // Pipeline Settings
  // Step metadata: tier = 'free' | 'key' | 'premium'
  const PIPELINE_STEP_META = {
    acoustid:        { label: 'AcoustID & Waveform Fingerprinting', tier: 'free',    desc: 'Audio fingerprinting — no key needed' },
    musicbrainz:     { label: 'MusicBrainz Text Search',            tier: 'free',    desc: 'Open music database — no key needed' },
    itunes:          { label: 'iTunes Search API',                  tier: 'free',    desc: 'Apple catalog — no key needed, 1000×1000 art' },
    spotify:         { label: 'Spotify Web API',                    tier: 'premium', desc: 'BPM, Key, studio albums — requires Spotify Dev account' },
    vgmdb:           { label: 'VGMdb Soundtrack API',               tier: 'free',    desc: 'Japanese/game OSTs — no key needed' },
    theaudiodb:      { label: 'TheAudioDB',                         tier: 'key',     desc: 'Genre & artwork fallback — public key included' },
    lastfm:          { label: 'Last.fm Community Tags',             tier: 'key',     desc: 'Genre tags — requires free Last.fm key' },
    discogs:         { label: 'Discogs Master Release',             tier: 'key',     desc: 'Physical release dates — requires free Discogs token' },
    coverartarchive: { label: 'Cover Art Archive Lookup',           tier: 'free',    desc: 'MusicBrainz artwork — no key needed' },
    gemini_referee:  { label: 'Gemini AI Referee',                  tier: 'premium', desc: 'Compilation cleanup & AI arbitration — requires Gemini key' },
    lrclib:          { label: 'LRCLIB Lyrics Retrieval',            tier: 'free',    desc: 'Synced & plain lyrics — no key needed' },
    genius:          { label: 'Genius Lyrics Fallback',             tier: 'key',     desc: 'Lyrics links — requires free Genius token' },
  };

  const PIPELINE_PRESETS = [
    {
      id: 'free',
      name: '🆓 Free Tier',
      badge: 'No API Required',
      desc: 'Zero setup. Uses only open, keyless APIs. Best for trying the app.',
      color: '#6b7280',
      glowColor: 'rgba(107,114,128,0.25)',
      recommended: false,
      steps: [
        { id: 'acoustid',        enabled: true  },
        { id: 'musicbrainz',     enabled: true  },
        { id: 'itunes',          enabled: true  },
        { id: 'spotify',         enabled: false },
        { id: 'vgmdb',           enabled: true  },
        { id: 'theaudiodb',      enabled: false },
        { id: 'lastfm',          enabled: false },
        { id: 'discogs',         enabled: false },
        { id: 'coverartarchive', enabled: true  },
        { id: 'gemini_referee',  enabled: false },
        { id: 'lrclib',          enabled: true  },
        { id: 'genius',          enabled: false },
      ],
      geminiEnabled: false,
    },
    {
      id: 'personal',
      name: '🔑 Personal API',
      badge: 'Recommended',
      desc: 'Great results with free API keys. Gemini AI referee resolves conflicts.',
      color: '#7c3aed',
      glowColor: 'rgba(124,58,237,0.25)',
      recommended: true,
      steps: [
        { id: 'acoustid',        enabled: true  },
        { id: 'musicbrainz',     enabled: true  },
        { id: 'itunes',          enabled: true  },
        { id: 'spotify',         enabled: false },
        { id: 'vgmdb',           enabled: true  },
        { id: 'theaudiodb',      enabled: true  },
        { id: 'lastfm',          enabled: true  },
        { id: 'discogs',         enabled: true  },
        { id: 'coverartarchive', enabled: true  },
        { id: 'gemini_referee',  enabled: true  },
        { id: 'lrclib',          enabled: true  },
        { id: 'genius',          enabled: true  },
      ],
      geminiEnabled: true,
    },
    {
      id: 'fullstack',
      name: '🚀 Full Stack',
      badge: 'Best Results',
      desc: 'All APIs enabled. BPM, Key, Spotify art, Gemini final aggregator.',
      color: '#059669',
      glowColor: 'rgba(5,150,105,0.25)',
      recommended: false,
      steps: [
        { id: 'acoustid',        enabled: true },
        { id: 'itunes',          enabled: true },
        { id: 'musicbrainz',     enabled: true },
        { id: 'spotify',         enabled: true },
        { id: 'lastfm',          enabled: true },
        { id: 'discogs',         enabled: true },
        { id: 'vgmdb',           enabled: true },
        { id: 'theaudiodb',      enabled: true },
        { id: 'coverartarchive', enabled: true },
        { id: 'gemini_referee',  enabled: true },
        { id: 'lrclib',          enabled: true },
        { id: 'genius',          enabled: true },
      ],
      geminiEnabled: true,
    },
  ];

  const [pipelineOrder, setPipelineOrder] = useState(() => {
    try {
      const stored = localStorage.getItem('pipelineOrder');
      if (stored) return JSON.parse(stored);
    } catch(e) {}
    return [
      { id: 'acoustid',        enabled: true  },
      { id: 'musicbrainz',     enabled: true  },
      { id: 'itunes',          enabled: true  },
      { id: 'spotify',         enabled: true  },
      { id: 'vgmdb',           enabled: true  },
      { id: 'theaudiodb',      enabled: true  },
      { id: 'lastfm',          enabled: true  },
      { id: 'discogs',         enabled: true  },
      { id: 'coverartarchive', enabled: true  },
      { id: 'gemini_referee',  enabled: true  },
      { id: 'lrclib',          enabled: true  },
      { id: 'genius',          enabled: true  },
    ];
  });
  
  const [useGeminiFinal, setUseGeminiFinal] = useState(() => {
    return localStorage.getItem('useGeminiFinal') === 'true';
  });

  const togglePipelineStep = (id) => {
    setPipelineOrder(prev => {
      const newOrder = prev.map(s => s.id === id ? { ...s, enabled: !s.enabled } : s);
      localStorage.setItem('pipelineOrder', JSON.stringify(newOrder));
      return newOrder;
    });
  };

  const movePipelineStep = (index, direction) => {
    setPipelineOrder(prev => {
      const newOrder = [...prev];
      if (direction === 'up' && index > 0) {
        const temp = newOrder[index];
        newOrder[index] = newOrder[index - 1];
        newOrder[index - 1] = temp;
      } else if (direction === 'down' && index < newOrder.length - 1) {
        const temp = newOrder[index];
        newOrder[index] = newOrder[index + 1];
        newOrder[index + 1] = temp;
      }
      localStorage.setItem('pipelineOrder', JSON.stringify(newOrder));
      return newOrder;
    });
  };

  // Organization settings
  const [organizeEnabled, setOrganizeEnabled] = useState(() => {
    return localStorage.getItem('organizeEnabled') === 'true';
  });
  const [organizePattern, setOrganizePattern] = useState(() => {
    return localStorage.getItem('organizePattern') || "{artist}/{album} ({year})/{track_number:02d} - {title}";
  });

  // Gemini Config & Model Selection State
  const [geminiFallbackModels, setGeminiFallbackModels] = useState([]);
  const [geminiModels, setGeminiModels] = useState([]);
  const [apiKeyStatus, setApiKeyStatus] = useState('missing');
  const [testStatuses, setTestStatuses] = useState({});
  const [customModelName, setCustomModelName] = useState('');
  const [customAddedModels, setCustomAddedModels] = useState([]);
  const [selectedAvailableModel, setSelectedAvailableModel] = useState('');
  const [isLoadingModels, setIsLoadingModels] = useState(false);

  // Provider Status & Redesigned Settings State
  const [providerStatuses, setProviderStatuses] = useState({});
  const [isLoadingProviders, setIsLoadingProviders] = useState(false);
  const [settingsSubTab, setSettingsSubTab] = useState('pipeline');

  const fetchProviderStatuses = async () => {
    setIsLoadingProviders(true);
    try {
      const res = await fetch(`${API_BASE}/providers/status`);
      const data = await res.json();
      if (res.ok && data.success && Array.isArray(data.providers)) {
        const statusMap = {};
        data.providers.forEach(p => {
          statusMap[p.id] = p;
        });
        setProviderStatuses(statusMap);
      }
    } catch (err) {
      console.error('Failed to fetch provider statuses:', err);
    } finally {
      setIsLoadingProviders(false);
    }
  };

  const fetchGeminiModels = async () => {
    setIsLoadingModels(true);
    try {
      const modelsRes = await fetch(`${API_BASE}/gemini/models`);
      const modelsData = await modelsRes.json();
      let mergedModels = [];
      if (modelsRes.ok && Array.isArray(modelsData.models)) {
        mergedModels = [...modelsData.models];
        setApiKeyStatus(modelsData.api_key_status);
      }

      const savedCustom = localStorage.getItem('customGeminiModels');
      if (savedCustom) {
        const parsed = JSON.parse(savedCustom);
        setCustomAddedModels(parsed);
        const existingNames = mergedModels.map(m => m.name);
        const customToAdd = parsed
          .filter(name => !existingNames.includes(name))
          .map(name => ({
            name: name,
            display_name: name.replace('models/', '') + ' (Custom)',
            description: 'Custom added user model.',
            supported: true,
            is_custom: true
          }));
        mergedModels = [...mergedModels, ...customToAdd];
      }

      setGeminiModels(mergedModels);
      setSelectedAvailableModel(prev => {
        if (prev && mergedModels.some(m => m.name === prev)) return prev;
        return mergedModels[0]?.name || '';
      });
    } catch (err) {
      console.error('Failed to fetch Gemini models:', err);
    } finally {
      setIsLoadingModels(false);
    }
  };

  // Fetch active model config, model list, and API provider readiness on mount
  useEffect(() => {
    const initAppConfig = async () => {
      try {
        await fetchProviderStatuses();

        // Fetch active model
        const configRes = await fetch(`${API_BASE}/gemini/config`);
        const configData = await configRes.json();
        if (configRes.ok) {
          setGeminiFallbackModels(configData.fallback_models || []);
        }

        await fetchGeminiModels();
      } catch (err) {
        console.error('Failed to fetch configuration:', err);
      }
    };
    initAppConfig();
  }, []);

  const handleUpdateFallbackModels = async (newModelsList) => {
    setGeminiFallbackModels(newModelsList);
    try {
      await fetch(`${API_BASE}/gemini/config`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ fallback_models: newModelsList })
      });
      showStatus(`Updated model priority list`, 'success');
    } catch (err) {
      console.error('Failed to save Gemini fallback models config:', err);
    }
  };

  const testModelAvailability = async (modelName) => {
    setTestStatuses(prev => ({
      ...prev,
      [modelName]: { state: 'testing', error: '' }
    }));

    try {
      const res = await fetch(`${API_BASE}/gemini/test-model`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ model_name: modelName })
      });
      const data = await res.json();
      if (res.ok && data.success) {
        setTestStatuses(prev => ({
          ...prev,
          [modelName]: { state: 'success', latency: data.latency, response_sample: data.response_sample }
        }));
      } else {
        setTestStatuses(prev => ({
          ...prev,
          [modelName]: { state: 'error', error: data.error || 'Connection failed' }
        }));
      }
    } catch (err) {
      setTestStatuses(prev => ({
        ...prev,
        [modelName]: { state: 'error', error: 'Network error connecting to backend API' }
      }));
    }
  };

  const handleAddCustomModel = async (modelName) => {
    if (!modelName.trim()) return;
    const cleanName = modelName.trim().startsWith('models/') ? modelName.trim() : `models/${modelName.trim()}`;

    if (!customAddedModels.includes(cleanName)) {
      const updated = [...customAddedModels, cleanName];
      setCustomAddedModels(updated);
      localStorage.setItem('customGeminiModels', JSON.stringify(updated));

      setGeminiModels(prev => {
        if (prev.some(m => m.name === cleanName)) return prev;
        return [
          ...prev,
          {
            name: cleanName,
            display_name: cleanName.replace('models/', '') + ' (Custom)',
            description: 'Custom added user model.',
            supported: true,
            is_custom: true
          }
        ];
      });
    }

    if (!geminiFallbackModels.includes(cleanName)) {
      await handleUpdateFallbackModels([...geminiFallbackModels, cleanName]);
      showStatus(`Added ${cleanName} to fallback priority list`, 'success');
    } else {
      showStatus('Model is already in the priority list!', 'warning');
    }

    setCustomModelName('');
  };

  // Per-song modification tracking (persisted in localStorage)
  const [modifiedFiles, setModifiedFiles] = useState(() => {
    try {
      const saved = localStorage.getItem('modifiedFiles');
      return saved ? JSON.parse(saved) : {};
    } catch {
      return {};
    }
  });

  const markFileModified = (savedPath, originalPath = null) => {
    setModifiedFiles(prev => {
      const next = { ...prev };
      if (originalPath && originalPath !== savedPath) {
        delete next[originalPath];
      }
      next[savedPath] = { modifiedAt: Date.now() };
      localStorage.setItem('modifiedFiles', JSON.stringify(next));
      return next;
    });
  };

  const clearModifiedMarks = () => {
    setModifiedFiles({});
    localStorage.removeItem('modifiedFiles');
    showStatus('Cleared modified track marks', 'info');
  };

  const splitFileName = (fileName = '') => {
    const idx = fileName.lastIndexOf('.');
    if (idx <= 0) return { stem: fileName, ext: '' };
    return { stem: fileName.slice(0, idx), ext: fileName.slice(idx) };
  };

  const stripLinksAndDomains = (text = '') => {
    if (!text) return '';
    let cleaned = String(text)
      .replace(/(?:https?|ftp):\/\/\S+/gi, '')
      .replace(/\bwww\.[a-z0-9-]+(?:\.[a-z0-9-]+)+(?:[/?#]\S*)?/gi, '')
      .replace(
        /(?:^|(?<=[\s([{_\-,/]))(?:[a-z0-9](?:[a-z0-9-]*[a-z0-9])?\.)+(?:com|ir|net|org|co|io|info|biz|me|tv|fm|cc|xyz|site|online|music|mp3|app|gg|uk|de|fr|ru|in|ca|au|us|eu|pro|club|fun|vip|top|link|ly|be)(?:\.[a-z]{2,3})?(?:[/?#]\S*)?(?=$|[\s)\]}|_\-,/.])/gi,
        ''
      );
    cleaned = cleaned.replace(/\(\s*\)|\[\s*\]|\{\s*\}/g, '');
    cleaned = cleaned.replace(/\s*[-|_•·]{2,}\s*/g, ' - ').replace(/\s{2,}/g, ' ').replace(/^[\s\-|_•·,]+|[\s\-|_•·,]+$/g, '');
    return cleaned.trim();
  };

  const persianToEnglish = (text = '') => {
    if (!text) return '';
    const digitMap = { '۰':'0','۱':'1','۲':'2','۳':'3','۴':'4','۵':'5','۶':'6','۷':'7','۸':'8','۹':'9','٠':'0','١':'1','٢':'2','٣':'3','٤':'4','٥':'5','٦':'6','٧':'7','٨':'8','٩':'9' };
    const normMap = { ...digitMap, 'ي':'ی', 'ى':'ی', 'ك':'ک', 'ة':'ه', 'أ':'ا', 'إ':'ا', 'ؤ':'و', 'ئ':'ی', 'ء':'', 'ـ':'', '،':',', '؛':';', '؟':'?', '«':'', '»':'', '\u200c':' ', '\u200f':'', '\u200e':'' };
    const charMap = { 'آ':'a','ا':'a','ب':'b','پ':'p','ت':'t','ث':'s','ج':'j','چ':'ch','ح':'h','خ':'kh','د':'d','ذ':'z','ر':'r','ز':'z','ژ':'zh','س':'s','ش':'sh','ص':'s','ض':'z','ط':'t','ظ':'z','غ':'gh','ف':'f','ق':'gh','ک':'k','گ':'g','ل':'l','م':'m','ن':'n' };
    const normalized = String(text).replace(/[\u0660-\u0669\u06F0-\u06F9يكةأإؤئءـ،؛؟«»\u200c\u200f\u200e]/g, ch => normMap[ch] ?? ch);
    const converted = normalized.replace(/[\u0600-\u06FF\uFB50-\uFDFF\uFE70-\uFEFF]+/g, word => {
      const cleanWord = word.replace(/[\u064b-\u065f\u0670]/g, '');
      let out = '';
      for (let i = 0; i < cleanWord.length; i++) {
        const ch = cleanWord[i];
        if (charMap[ch] !== undefined) out += charMap[ch];
        else if (ch === 'ع') out += (i === 0 ? 'a' : '');
        else if (ch === 'و') out += (i === 0 ? 'v' : 'o');
        else if (ch === 'ه') out += (i === cleanWord.length - 1 && cleanWord.length > 1 ? 'eh' : 'h');
        else if (ch === 'ی') out += (i === 0 ? 'y' : 'i');
        else out += ch;
      }
      return out ? out.charAt(0).toUpperCase() + out.slice(1) : '';
    });
    return converted.normalize('NFKD').replace(/[^\x20-\x7E]/g, '').replace(/\s{2,}/g, ' ').trim();
  };

  const toCleanEnglishFilename = (text = '') => {
    const clean = persianToEnglish(stripLinksAndDomains(text))
      .replace(/[\\/:*?"<>|]/g, '')
      .replace(/\s{2,}/g, ' ')
      .replace(/^[ .-]+|[ .-]+$/g, '');
    return clean;
  };

  const [editedFileStem, setEditedFileStem] = useState('');
  const [autoCheckOnEdit, setAutoCheckOnEdit] = useState(() => {
    return localStorage.getItem('autoCheckOnEdit') !== 'false';
  });
  const [isAutoChecking, setIsAutoChecking] = useState(false);
  const [autoCheckResult, setAutoCheckResult] = useState(null);
  const [autoCheckError, setAutoCheckError] = useState('');
  const autoCheckTimerRef = useRef(null);
  const autoCheckAbortRef = useRef(null);

  const cancelPendingAutoCheck = () => {
    if (autoCheckTimerRef.current) {
      clearTimeout(autoCheckTimerRef.current);
      autoCheckTimerRef.current = null;
    }
    if (autoCheckAbortRef.current) {
      autoCheckAbortRef.current.abort();
      autoCheckAbortRef.current = null;
    }
    setIsAutoChecking(false);
  };

  useEffect(() => {
    return () => cancelPendingAutoCheck();
  }, []);

  const hasUnsavedEdits = (file) => {
    if (!selectedFile || selectedFile.file_path !== file.file_path || !editedMeta) return false;
    const { stem: origStem } = splitFileName(file.file_name);
    if (editedFileStem !== origStem) return true;
    const keys = ['title', 'artist', 'album', 'album_artist', 'year', 'track_number', 'disc_number', 'genre', 'lyrics', 'synced_lyrics'];
    return keys.some(k => String(editedMeta[k] ?? '') !== String(file.tags?.[k] ?? ''));
  };

  // Batch Organizer State & Pause/Stop Controls
  const [selectedOrganizerFiles, setSelectedOrganizerFiles] = useState([]);
  const [batchMatches, setBatchMatches] = useState({});
  const [batchState, setBatchState] = useState('idle'); // 'idle', 'matching', 'saving'
  const [isBatchPaused, setIsBatchPaused] = useState(false);
  const [batchProgress, setBatchProgress] = useState({ current: 0, total: 0, text: '' });
  const batchPausedRef = useRef(false);
  const batchStoppedRef = useRef(false);
  const batchAbortControllerRef = useRef(null);

  const waitIfPaused = async () => {
    while (batchPausedRef.current && !batchStoppedRef.current) {
      await new Promise(resolve => setTimeout(resolve, 150));
    }
  };

  const handleTogglePauseBatch = () => {
    const nextPaused = !batchPausedRef.current;
    batchPausedRef.current = nextPaused;
    setIsBatchPaused(nextPaused);
    setBatchProgress(prev => ({
      ...prev,
      text: nextPaused
        ? `${prev.text.replace(' (Paused)', '')} (Paused)`
        : prev.text.replace(' (Paused)', '')
    }));
  };

  const handleStopBatch = () => {
    batchStoppedRef.current = true;
    batchPausedRef.current = false;
    setIsBatchPaused(false);
    batchAbortControllerRef.current?.abort();
    setBatchProgress(prev => ({ ...prev, text: 'Stopping after current step...' }));
  };

  const handleToggleSelectFile = (filePath) => {
    setSelectedOrganizerFiles(prev => 
      prev.includes(filePath)
        ? prev.filter(f => f !== filePath)
        : [...prev, filePath]
    );
  };

  const handleToggleSelectAll = () => {
    if (selectedOrganizerFiles.length === files.length) {
      setSelectedOrganizerFiles([]);
    } else {
      setSelectedOrganizerFiles(files.map(f => f.file_path));
    }
  };

  const runBatchAutoMatch = async () => {
    if (selectedOrganizerFiles.length === 0) return;
    batchPausedRef.current = false;
    batchStoppedRef.current = false;
    setIsBatchPaused(false);
    setBatchState('matching');
    setBatchProgress({ current: 0, total: selectedOrganizerFiles.length, text: 'Preparing batch identification...' });
    
    let count = 0;
    let matchedCount = 0;
    
    for (const filePath of selectedOrganizerFiles) {
      await waitIfPaused();
      if (batchStoppedRef.current) break;

      count++;
      setBatchProgress(prev => ({ 
        ...prev, 
        current: count, 
        text: `Identifying track ${count} of ${selectedOrganizerFiles.length}...` 
      }));
      
      const controller = new AbortController();
      batchAbortControllerRef.current = controller;

      try {
        const res = await fetch(`${API_BASE}/identify`, {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          signal: controller.signal,
          body: JSON.stringify({ 
            file_path: filePath, 
            pipeline: pipelineOrder.filter(s => s.enabled).map(s => s.id), 
            use_gemini_final: useGeminiFinal 
          })
        });
        const data = await res.json().catch(() => ({}));
        if (res.ok && data.success) {
          matchedCount++;
          setBatchMatches(prev => ({ ...prev, [filePath]: data.metadata }));
        } else {
          console.error(`Batch identify failed for ${filePath}:`, data.detail || res.statusText);
        }
      } catch (err) {
        if (err.name === 'AbortError') {
          break;
        }
        console.error(`Batch identify failed for ${filePath}:`, err);
      } finally {
        if (batchAbortControllerRef.current === controller) {
          batchAbortControllerRef.current = null;
        }
      }

      if (batchStoppedRef.current) break;
    }
    
    const wasStopped = batchStoppedRef.current;
    batchPausedRef.current = false;
    batchStoppedRef.current = false;
    setIsBatchPaused(false);
    setBatchState('idle');

    if (wasStopped) {
      showStatus(`Stopped auto-match: ${matchedCount} track(s) matched before stop`, 'warning');
    } else {
      showStatus(
        matchedCount > 0
          ? `Identified ${matchedCount} of ${selectedOrganizerFiles.length} track(s) successfully`
          : 'Could not identify any of the selected tracks',
        matchedCount > 0 ? 'success' : 'warning'
      );
    }
  };

  const runBatchSave = async () => {
    const filesToSave = selectedOrganizerFiles.filter(filePath => batchMatches[filePath]);
    if (filesToSave.length === 0) {
      showStatus('No matches are ready to be saved. Run "Auto-Match Selected" first.', 'warning');
      return;
    }

    // Release any active playback handle before writing/moving files on Windows
    if (playingFile && filesToSave.includes(playingFile.file_path)) {
      stopAudioPlayer();
    }
    
    batchPausedRef.current = false;
    batchStoppedRef.current = false;
    setIsBatchPaused(false);
    setBatchState('saving');
    setBatchProgress({ current: 0, total: filesToSave.length, text: 'Applying batch updates...' });
    
    let count = 0;
    const succeededFiles = [];
    const failedFiles = [];
    let moveWarnings = 0;

    for (const filePath of filesToSave) {
      await waitIfPaused();
      if (batchStoppedRef.current) break;

      count++;
      setBatchProgress(prev => ({ 
        ...prev, 
        current: count, 
        text: `Saving tags for track ${count} of ${filesToSave.length}...` 
      }));
      
      const fileObj = files.find(f => f.file_path === filePath);
      const existingTags = fileObj?.tags || {};
      const proposed = batchMatches[filePath];
      const mergedMetadata = { ...existingTags };
      Object.entries(proposed).forEach(([k, v]) => {
        if (v !== undefined && v !== null && v !== '') {
          mergedMetadata[k] = v;
        }
      });

      const controller = new AbortController();
      batchAbortControllerRef.current = controller;

      try {
        const payload = {
          file_path: filePath,
          metadata: mergedMetadata,
          cover_url: mergedMetadata.cover_url || null,
          organize: true,
          organize_pattern: organizeEnabled
            ? (organizePattern || "{artist}/{album} ({year})/{track_number:02d} - {title}")
            : "{artist} - {title}",
          output_directory: customOutDir || null
        };
        
        const res = await fetch(`${API_BASE}/write-tags`, {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          signal: controller.signal,
          body: JSON.stringify(payload)
        });
        const data = await res.json().catch(() => ({}));
        if (res.ok && data.success) {
          succeededFiles.push(filePath);
          markFileModified(data.saved_path || filePath, filePath);
          if (data.move_error) {
            moveWarnings++;
            console.warn(`Batch move warning for ${filePath}:`, data.move_error);
          }
        } else {
          const errorDetail = data.detail || res.statusText || 'Failed to save tags';
          failedFiles.push({ filePath, error: errorDetail });
          console.error(`Batch save failed for ${filePath}:`, errorDetail);
        }
      } catch (err) {
        if (err.name === 'AbortError') {
          break;
        }
        failedFiles.push({ filePath, error: err.message || 'Network error' });
        console.error(`Batch save failed for ${filePath}:`, err);
      } finally {
        if (batchAbortControllerRef.current === controller) {
          batchAbortControllerRef.current = null;
        }
      }

      if (batchStoppedRef.current) break;
    }
    
    // Clear batch matches and selection only for succeeded files so failed/unprocessed ones remain
    if (succeededFiles.length > 0) {
      setBatchMatches(prev => {
        const next = { ...prev };
        succeededFiles.forEach(f => delete next[f]);
        return next;
      });
      setSelectedOrganizerFiles(prev => prev.filter(f => !succeededFiles.includes(f)));
    }
    
    const wasStopped = batchStoppedRef.current;
    batchPausedRef.current = false;
    batchStoppedRef.current = false;
    setIsBatchPaused(false);
    setBatchState('idle');

    if (wasStopped) {
      showStatus(`Stopped batch apply: ${succeededFiles.length} saved, ${failedFiles.length} failed`, 'warning');
    } else if (failedFiles.length === 0 && moveWarnings === 0) {
      showStatus(`Applied metadata to ${succeededFiles.length} track(s) successfully!`, 'success');
    } else if (succeededFiles.length > 0) {
      showStatus(
        `Applied ${succeededFiles.length} track(s), ${failedFiles.length} failed${moveWarnings ? `, ${moveWarnings} rename warning(s)` : ''}`,
        'warning'
      );
    } else {
      showStatus(`Batch apply failed: ${failedFiles[0]?.error || 'Unknown error'}`, 'error');
    }

    if (succeededFiles.length > 0) {
      performScan(scanPath);
    }
  };

  // Scan directory on load if path exists in localstorage
  useEffect(() => {
    const savedPath = localStorage.getItem('scanPath');
    if (savedPath) {
      setScanPath(savedPath);
      performScan(savedPath);
    }
  }, []);

  const showStatus = (text, type = 'info', timeout = 5000) => {
    setStatusMessage({ type, text });
    if (timeout > 0) {
      setTimeout(() => {
        setStatusMessage(prev => prev.text === text ? { type: '', text: '' } : prev);
      }, timeout);
    }
  };

  const performScan = async (path) => {
    if (!path) return;
    setIsScanning(true);
    showStatus('Scanning directory...', 'info', 0);
    try {
      const res = await fetch(`${API_BASE}/scan?path=${encodeURIComponent(path)}`);
      const data = await res.json();
      if (res.ok && data.success) {
        setFiles(data.files);
        localStorage.setItem('scanPath', path);
        showStatus(`Scanned ${data.files.length} audio files successfully`, 'success');
        checkForDuplicates(data.files, false);
      } else {
        showStatus(data.detail || 'Failed to scan directory', 'error');
      }
    } catch (err) {
      showStatus('Failed to connect to backend api', 'error');
    } finally {
      setIsScanning(false);
    }
  };

  const runManualAutoCheck = async (file, metaSnapshot) => {
    if (!file || !metaSnapshot) return;
    if (!metaSnapshot.title?.trim() && !metaSnapshot.artist?.trim()) {
      setAutoCheckResult(null);
      setAutoCheckError('');
      return;
    }

    if (autoCheckAbortRef.current) {
      autoCheckAbortRef.current.abort();
    }
    const controller = new AbortController();
    autoCheckAbortRef.current = controller;
    setIsAutoChecking(true);
    setAutoCheckError('');

    try {
      const res = await fetch(`${API_BASE}/identify`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        signal: controller.signal,
        body: JSON.stringify({
          file_path: file.file_path,
          pipeline: pipelineOrder.filter(s => s.enabled).map(s => s.id),
          use_gemini_final: useGeminiFinal,
          metadata_hints: metaSnapshot,
          skip_acoustid: true,
        }),
      });
      const data = await res.json().catch(() => ({}));
      if (res.ok && data.success) {
        setAutoCheckResult(data.metadata);
      } else {
        setAutoCheckError(data.detail || 'API auto-check returned no match');
      }
    } catch (err) {
      if (err.name === 'AbortError') return;
      setAutoCheckError('Failed to reach API for auto-check');
    } finally {
      if (autoCheckAbortRef.current === controller) {
        autoCheckAbortRef.current = null;
        setIsAutoChecking(false);
      }
    }
  };

  const handleSelectFile = (file) => {
    cancelPendingAutoCheck();
    setAutoCheckResult(null);
    setAutoCheckError('');
    setSelectedFile(file);
    setEditedMeta({ ...file.tags });
    setEditedFileStem(splitFileName(file.file_name).stem);
    setManualSearchQuery('');
  };

  const handleFieldChange = (key, value) => {
    const nextMeta = { ...(editedMeta || {}), [key]: value };
    setEditedMeta(nextMeta);

    if (autoCheckOnEdit && selectedFile && ['title', 'artist', 'album', 'year'].includes(key)) {
      if (autoCheckTimerRef.current) {
        clearTimeout(autoCheckTimerRef.current);
      }
      const targetFile = selectedFile;
      autoCheckTimerRef.current = setTimeout(() => {
        autoCheckTimerRef.current = null;
        runManualAutoCheck(targetFile, nextMeta);
      }, 1200);
    }
  };

  // Direct File Deletion & Duplicate Detection State
  const [deleteConfirmState, setDeleteConfirmState] = useState({ open: false, files: [], title: '', message: '' });
  const [isDeleting, setIsDeleting] = useState(false);
  const [duplicateGroups, setDuplicateGroups] = useState([]);
  const [duplicateCount, setDuplicateCount] = useState(0);
  const [isCheckingDuplicates, setIsCheckingDuplicates] = useState(false);
  const [showDuplicateModal, setShowDuplicateModal] = useState(false);
  const [selectedDuplicatesToRemove, setSelectedDuplicatesToRemove] = useState([]);

  const checkForDuplicates = async (fileList = files, openModal = true) => {
    if (!fileList || fileList.length < 2) {
      setDuplicateGroups([]);
      setDuplicateCount(0);
      setSelectedDuplicatesToRemove([]);
      if (openModal) {
        showStatus('Need at least 2 tracks to check for duplicates', 'info');
      }
      return;
    }
    setIsCheckingDuplicates(true);
    try {
      const res = await fetch(`${API_BASE}/find-duplicates`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ file_paths: fileList.map(f => f.file_path) })
      });
      const data = await res.json().catch(() => ({}));
      if (res.ok && data.success) {
        const groups = data.groups || [];
        const count = data.duplicate_count || 0;
        setDuplicateGroups(groups);
        setDuplicateCount(count);
        const preselected = [];
        groups.forEach(g => {
          g.files.forEach(f => {
            if (!f.recommended_keep) preselected.push(f.file_path);
          });
        });
        setSelectedDuplicatesToRemove(preselected);

        if (openModal) {
          if (groups.length === 0) {
            showStatus('No duplicate tracks found!', 'success');
          } else {
            setShowDuplicateModal(true);
          }
        }
      } else if (openModal) {
        showStatus(data.detail || 'Failed to check duplicates', 'error');
      }
    } catch (err) {
      console.error('Duplicate check failed:', err);
      if (openModal) {
        showStatus('Failed to check duplicates', 'error');
      }
    } finally {
      setIsCheckingDuplicates(false);
    }
  };

  const requestDeleteFiles = (filePaths, title, message) => {
    if (!filePaths || filePaths.length === 0) return;
    setDeleteConfirmState({ open: true, files: filePaths, title, message });
  };

  const executeDeleteFiles = async (filePaths) => {
    if (!filePaths || filePaths.length === 0) return;
    setIsDeleting(true);
    if (playingFile && filePaths.includes(playingFile.file_path)) {
      stopAudioPlayer();
    }
    try {
      const res = await fetch(`${API_BASE}/delete-files`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ file_paths: filePaths })
      });
      const data = await res.json().catch(() => ({}));
      const deletedList = data.deleted || [];
      const failedList = data.failed || [];

      if (deletedList.length > 0) {
        const deletedSet = new Set(deletedList);
        const remainingFiles = files.filter(f => !deletedSet.has(f.file_path));
        setFiles(remainingFiles);
        setSelectedOrganizerFiles(prev => prev.filter(p => !deletedSet.has(p)));
        setSelectedTranscodeFiles(prev => prev.filter(p => !deletedSet.has(p)));
        setBatchMatches(prev => {
          const next = { ...prev };
          deletedList.forEach(p => delete next[p]);
          return next;
        });
        setModifiedFiles(prev => {
          const next = { ...prev };
          deletedList.forEach(p => delete next[p]);
          localStorage.setItem('modifiedFiles', JSON.stringify(next));
          return next;
        });
        if (selectedFile && deletedSet.has(selectedFile.file_path)) {
          setSelectedFile(null);
          setEditedMeta(null);
          setShowDiffModal(false);
        }
        checkForDuplicates(remainingFiles, false);
      }

      if (failedList.length === 0) {
        showStatus(`Removed ${deletedList.length} file(s) from disk`, 'success');
      } else if (deletedList.length > 0) {
        showStatus(`Removed ${deletedList.length} file(s), ${failedList.length} failed`, 'warning');
      } else {
        showStatus(`Failed to delete file(s): ${failedList[0]?.error || 'Unknown error'}`, 'error');
      }
    } catch (err) {
      console.error('Delete request failed:', err);
      showStatus('Failed to delete files', 'error');
    } finally {
      setIsDeleting(false);
      setDeleteConfirmState({ open: false, files: [], title: '', message: '' });
    }
  };

  const handleResetGeminiDefaults = async () => {
    try {
      const res = await fetch(`${API_BASE}/gemini/reset-defaults`, { method: 'POST' });
      const data = await res.json().catch(() => ({}));
      if (res.ok && data.success) {
        setGeminiFallbackModels(data.fallback_models || []);
        showStatus('Reset Gemini models to current API defaults (3.8 / 3.5 / flash-lite)', 'success');
      } else {
        showStatus(data.detail || 'Failed to reset Gemini models', 'error');
      }
    } catch (err) {
      console.error('Reset defaults failed:', err);
      showStatus('Failed to reset Gemini models', 'error');
    }
  };

  const autoIdentify = async (file, forceQuery = null) => {
    setIsIdentifying(true);
    showStatus(`Identifying track: ${file.file_name}...`, 'info', 0);
    try {
      const payload = { 
        file_path: file.file_path,
        pipeline: pipelineOrder.filter(s => s.enabled).map(s => s.id),
        use_gemini_final: useGeminiFinal
      };
      if (forceQuery) {
        payload.query = forceQuery;
      }
      
      const res = await fetch(`${API_BASE}/identify`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify(payload)
      });
      const data = await res.json();
      
      if (res.ok && data.success) {
        setSelectedFile(file);
        setOriginalMeta({ ...file.tags });
        setProposedMeta(data.metadata);
        setShowDiffModal(true);
        showStatus('Track identified. Review changes before saving.', 'success');
      } else {
        showStatus(data.detail || 'Could not identify track', 'error');
      }
    } catch (err) {
      showStatus('Connection to api failed', 'error');
    } finally {
      setIsIdentifying(false);
    }
  };

  const saveTags = async (metadata, coverUrl = null, doOrganize = null, patternOverride = null) => {
    cancelPendingAutoCheck();
    // Release active audio handle if saving/moving the currently playing track
    if (playingFile && selectedFile && playingFile.file_path === selectedFile.file_path) {
      stopAudioPlayer();
    }
    setIsSaving(true);
    showStatus('Writing tags and saving...', 'info', 0);
    try {
      const payload = {
        file_path: selectedFile.file_path,
        metadata: metadata,
        cover_url: coverUrl || metadata.cover_url || null,
        organize: doOrganize !== null ? doOrganize : organizeEnabled,
        organize_pattern: patternOverride || organizePattern || "{artist} - {title}",
        output_directory: customOutDir || null
      };

      if (doOrganize === null) {
        const { stem: origStem, ext: origExt } = splitFileName(selectedFile.file_name);
        const trimmedStem = editedFileStem.trim();
        if (trimmedStem && trimmedStem !== origStem) {
          payload.new_file_name = `${trimmedStem}${origExt}`;
        }
      }

      const res = await fetch(`${API_BASE}/write-tags`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify(payload)
      });
      const data = await res.json();

      if (res.ok && data.success) {
        const savedPath = selectedFile.file_path;
        markFileModified(data.saved_path || savedPath, savedPath);
        setBatchMatches(prev => {
          if (!prev[savedPath]) return prev;
          const next = { ...prev };
          delete next[savedPath];
          return next;
        });
        setSelectedOrganizerFiles(prev => prev.filter(p => p !== savedPath));
        showStatus(data.move_error ? `Tags saved, but file move failed: ${data.move_error}` : 'Tags saved successfully!', data.move_error ? 'warning' : 'success');
        setShowDiffModal(false);
        setAutoCheckResult(null);
        setAutoCheckError('');
        // Refresh scanned files
        performScan(scanPath);
        // Clear selection or update local selection
        setSelectedFile(null);
        setEditedMeta(null);
        setEditedFileStem('');
      } else {
        showStatus(data.detail || 'Failed to save tags', 'error');
      }
    } catch (err) {
      showStatus('Connection failed', 'error');
    } finally {
      setIsSaving(false);
    }
  };

  // Synced Lyrics Helper
  const parseLrcText = (lrcText) => {
    if (!lrcText) return [];
    const lines = lrcText.split('\n');
    const syncPoints = [];
    const pattern = /\[(\d+):(\d+)\.(\d+)\](.*)/;
    
    for (let line of lines) {
      const match = pattern.exec(line.trim());
      if (match) {
        const mins = parseInt(match[1]);
        const secs = parseInt(match[2]);
        const cs = parseInt(match[3]);
        const text = match[4].trim();
        syncPoints.push({
          time: `${mins.toString().padStart(2, '0')}:${secs.toString().padStart(2, '0')}.${cs.toString().padStart(2, '0')}`,
          text
        });
      }
    }
    return syncPoints;
  };

  // Format Converters
  const handleToggleTranscodeSelect = (filePath) => {
    setSelectedTranscodeFiles(prev => 
      prev.includes(filePath) 
        ? prev.filter(f => f !== filePath)
        : [...prev, filePath]
    );
  };

  const handleTranscodeBatch = async () => {
    if (selectedTranscodeFiles.length === 0) {
      showStatus('Please select files to convert', 'warning');
      return;
    }

    showStatus(`Starting conversion of ${selectedTranscodeFiles.length} file(s)...`, 'info', 0);
    
    for (const filePath of selectedTranscodeFiles) {
      setTranscodeProgress(prev => ({ ...prev, [filePath]: 'converting' }));
      try {
        const res = await fetch(`${API_BASE}/convert`, {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({
            file_path: filePath,
            target_format: targetFormat,
            bitrate: targetBitrate,
            delete_source: deleteSource
          })
        });
        
        if (res.ok) {
          setTranscodeProgress(prev => ({ ...prev, [filePath]: 'done' }));
        } else {
          setTranscodeProgress(prev => ({ ...prev, [filePath]: 'failed' }));
        }
      } catch (err) {
        setTranscodeProgress(prev => ({ ...prev, [filePath]: 'failed' }));
      }
    }
    showStatus('Batch transcoding completed!', 'success');
    performScan(scanPath);
    setSelectedTranscodeFiles([]);
  };

  // Gemini chat handles removed as per user request

  return (
    <div className="app-container">
      {/* HEADER BAR */}
      <header className="header">
        <div className="logo">
          AION <span className="logo-sub">TRACK ARCHIVE ORGANIZER</span>
        </div>
        
        <nav className="nav-tabs">
          <button 
            className={`nav-tab ${activeTab === 'organizer' ? 'active' : ''}`}
            onClick={() => setActiveTab('organizer')}
          >
            <Music size={16} /> Organizer
          </button>
          <button 
            className={`nav-tab ${activeTab === 'transcoder' ? 'active' : ''}`}
            onClick={() => setActiveTab('transcoder')}
          >
            <FileAudio size={16} /> Transcoder
          </button>
          <button 
            className={`nav-tab ${activeTab === 'settings' ? 'active' : ''}`}
            onClick={() => setActiveTab('settings')}
          >
            <Settings size={16} /> Settings
          </button>
        </nav>

        <div className="flex items-center gap-2">
          {statusMessage.text && (
            <div className={`badge ${
              statusMessage.type === 'success' ? 'badge-identified' : 
              statusMessage.type === 'error' ? 'badge-unidentified' : 'badge-lyrics'
            }`}>
              {statusMessage.text}
            </div>
          )}
        </div>
      </header>

      {/* WORKSPACE AREA */}
      <main className="main-workspace">
        
        {/* LEFT PANEL - LIBRARY SCANNER & LIST */}
        <section className="left-panel">
          
          {/* Scanner Path Input */}
          <div className="glass-panel scanner-bar">
            <FolderOpen size={20} className="text-muted" />
            <input 
              type="text" 
              className="input-text"
              placeholder="Enter absolute directory path (e.g. C:\Users\Username\Downloads)"
              value={scanPath}
              onChange={(e) => setScanPath(e.target.value)}
            />
            <button 
              className="btn-primary"
              disabled={isScanning}
              onClick={() => performScan(scanPath)}
            >
              {isScanning ? <RefreshCw className="animate-spin" size={16} /> : <Search size={16} />}
              {isScanning ? 'Scanning...' : 'Scan Directory'}
            </button>
          </div>

          {/* Active APIs Strip */}
          {(() => {
            const activeIds = [
              ...pipelineOrder.filter(s => s.enabled).map(s => s.id),
              ...(useGeminiFinal ? ['gemini_final_aggregator'] : [])
            ];
            const readyCount = activeIds.filter(id => {
              const p = providerStatuses[id];
              return !p || p.configured;
            }).length;
            return (
              <div className="glass-panel active-apis-bar">
                <div className="flex items-center gap-2 flex-shrink-0">
                  <span className="text-xs font-semibold text-secondary">Active APIs</span>
                  <span className="summary-chip">{activeIds.length} active · {readyCount} ready</span>
                </div>
                <div className="active-apis-pills">
                  {activeIds.length === 0 ? (
                    <span className="text-xs text-muted">No APIs enabled</span>
                  ) : activeIds.map(id => {
                    const p = providerStatuses[id];
                    const label = id === 'gemini_final_aggregator'
                      ? 'Gemini Final'
                      : (PIPELINE_STEP_META[id]?.label.split(' ')[0] || id);
                    const status = p?.status || 'ready';
                    const pillClass = status === 'ready'
                      ? 'api-pill-ready'
                      : status === 'public_fallback'
                      ? 'api-pill-public'
                      : 'api-pill-missing';
                    return (
                      <span
                        key={id}
                        className={`api-pill ${pillClass}`}
                        title={p ? `${p.name}: ${p.note}` : label}
                      >
                        <span className="api-pill-dot" />
                        {label}
                      </span>
                    );
                  })}
                </div>
                <button
                  className="btn-xs flex-shrink-0"
                  onClick={() => {
                    setActiveTab('settings');
                    setSettingsSubTab('pipeline');
                  }}
                >
                  <Settings size={11} /> Configure
                </button>
              </div>
            );
          })()}

          {/* Batch Actions Panel */}
          {selectedOrganizerFiles.length > 0 && (
            <div className="glass-panel p-4 flex flex-col gap-2" style={{ borderLeft: '4px solid var(--accent-primary)', marginBottom: '0.5rem' }}>
              <div className="flex justify-between items-center">
                <span className="text-sm font-semibold text-primary">
                  {selectedOrganizerFiles.length} track(s) selected
                </span>
                <div className="flex gap-2">
                  <button 
                    className="btn-primary text-xs" 
                    style={{ padding: '0.4rem 0.8rem' }}
                    disabled={batchState !== 'idle'}
                    onClick={runBatchAutoMatch}
                  >
                    <Sparkles size={12} /> Auto-Match Selected
                  </button>
                  <button 
                    className="btn-secondary text-xs" 
                    style={{ padding: '0.4rem 0.8rem' }}
                    disabled={batchState !== 'idle'}
                    onClick={runBatchSave}
                  >
                    <Save size={12} /> Apply Matches
                  </button>
                  <button 
                    className="btn-secondary text-xs" 
                    style={{ padding: '0.4rem 0.8rem', background: 'rgba(244, 63, 94, 0.1)', color: 'var(--accent-error)' }}
                    disabled={batchState !== 'idle'}
                    onClick={() => {
                      setSelectedOrganizerFiles([]);
                      setBatchMatches({});
                    }}
                  >
                    Clear Selection
                  </button>
                  <button 
                    className="btn-danger text-xs" 
                    style={{ padding: '0.4rem 0.8rem' }}
                    disabled={batchState !== 'idle' || isDeleting}
                    onClick={() => requestDeleteFiles(
                      selectedOrganizerFiles,
                      'Delete Selected Files?',
                      `This will permanently delete ${selectedOrganizerFiles.length} selected audio file(s) from disk.`
                    )}
                  >
                    <Trash2 size={12} /> Delete Selected
                  </button>
                </div>
              </div>

              {/* Progress indicators with Pause/Resume & Stop */}
              {batchState !== 'idle' && (
                <div className="mt-2">
                  <div className="flex justify-between items-center text-xs text-secondary mb-1 gap-2">
                    <span className="truncate">{batchProgress.text}</span>
                    <div className="flex items-center gap-3 flex-shrink-0">
                      <span className="font-mono">{batchProgress.current} / {batchProgress.total}</span>
                      <div className="batch-progress-controls">
                        <button
                          className="btn-progress-ctrl"
                          onClick={handleTogglePauseBatch}
                          title={isBatchPaused ? 'Resume batch operation' : 'Pause before next track'}
                        >
                          {isBatchPaused ? <Play size={11} /> : <Pause size={11} />}
                          {isBatchPaused ? 'Resume' : 'Pause'}
                        </button>
                        <button
                          className="btn-progress-ctrl danger"
                          onClick={handleStopBatch}
                          title="Stop batch operation"
                        >
                          <Square size={11} /> Stop
                        </button>
                      </div>
                    </div>
                  </div>
                  <div className="batch-progress-track">
                    <div
                      className={`batch-progress-fill ${isBatchPaused ? 'paused' : ''}`}
                      style={{
                        width: `${batchProgress.total > 0 ? (batchProgress.current / batchProgress.total) * 100 : 0}%`
                      }}
                    ></div>
                  </div>
                </div>
              )}
            </div>
          )}

          {/* Scanned Tracks List */}
          <div className="glass-panel file-list-container">
            {files.length === 0 ? (
              <div className="text-center p-4 text-muted">
                <Music size={48} className="mb-4 text-muted mx-auto" />
                <p>No audio files loaded. Input a directory path and scan to get started.</p>
              </div>
            ) : (
              <div>
                <div className="file-list-summary">
                  <div className="flex items-center gap-2 flex-wrap">
                    <span>
                      Tracks: <strong>{files.length}</strong> · Modified: <strong>{files.filter(f => modifiedFiles[f.file_path]).length}</strong> / {files.length}
                    </span>
                    {duplicateGroups.length > 0 && (
                      <button
                        className="badge badge-dup-warning flex items-center gap-1"
                        onClick={() => setShowDuplicateModal(true)}
                        title="Review and remove duplicate tracks"
                      >
                        <AlertTriangle size={11} /> {duplicateCount} Duplicate(s) Found
                      </button>
                    )}
                  </div>
                  <div className="flex items-center gap-2">
                    <button
                      className="btn-xs"
                      onClick={() => checkForDuplicates(files, true)}
                      disabled={isCheckingDuplicates || files.length < 2}
                    >
                      <RefreshCw size={11} className={isCheckingDuplicates ? 'animate-spin' : ''} />
                      {isCheckingDuplicates ? 'Checking...' : 'Find Duplicates'}
                    </button>
                    {files.some(f => modifiedFiles[f.file_path]) && (
                      <button className="btn-xs" onClick={clearModifiedMarks}>
                        Clear Modified Marks
                      </button>
                    )}
                  </div>
                </div>
                <div className="table-header">
                  <span onClick={(e) => e.stopPropagation()} style={{ display: 'flex', alignItems: 'center' }}>
                    <input 
                      type="checkbox" 
                      checked={selectedOrganizerFiles.length === files.length && files.length > 0} 
                      onChange={handleToggleSelectAll} 
                    />
                  </span>
                  <span>File Name</span>
                  <span>Size</span>
                  <span>Format</span>
                  <span>Tags Info</span>
                  <span>Action</span>
                </div>
                
                {files.map((file) => {
                  const isUnsaved = hasUnsavedEdits(file);
                  const modInfo = modifiedFiles[file.file_path];
                  const isThisPlaying = playingFile?.file_path === file.file_path;
                  return (
                  <div 
                    key={file.file_path} 
                    className={`file-row ${selectedFile?.file_path === file.file_path ? 'selected' : ''} ${isThisPlaying ? 'playing' : ''}`}
                    onClick={() => handleSelectFile(file)}
                  >
                    <div onClick={(e) => e.stopPropagation()} style={{ display: 'flex', alignItems: 'center' }}>
                      <input 
                        type="checkbox" 
                        checked={selectedOrganizerFiles.includes(file.file_path)} 
                        onChange={() => handleToggleSelectFile(file.file_path)} 
                      />
                    </div>

                    <div className="flex items-center gap-2 min-w-0">
                      <button
                        className={`btn-play-row ${isThisPlaying && isPlaying ? 'active' : ''}`}
                        onClick={(e) => {
                          e.stopPropagation();
                          playTrack(file);
                        }}
                        title={isThisPlaying && isPlaying ? 'Pause' : 'Play track'}
                      >
                        {isThisPlaying && isPlaying ? <Pause size={12} /> : <Play size={12} />}
                      </button>
                      <div className="file-name-cell min-w-0">
                        <span>{file.file_name}</span>
                        <span className="file-path-sub">{file.file_path}</span>
                      </div>
                    </div>
                    
                    <span>{file.file_size_mb} MB</span>
                    
                    <span>
                      <span className="badge badge-lyrics">{file.format}</span>
                    </span>
                    
                    <div className="flex gap-2" style={{ flexWrap: 'wrap' }}>
                      {isUnsaved ? (
                        <span className="badge badge-unsaved flex items-center gap-1" title="Track has unsaved changes in the editor">
                          <AlertTriangle size={10} /> Unsaved
                        </span>
                      ) : modInfo ? (
                        <span
                          className="badge badge-modified flex items-center gap-1"
                          title={`Modified on ${new Date(modInfo.modifiedAt).toLocaleString()}`}
                        >
                          <CheckCircle2 size={10} /> Modified
                        </span>
                      ) : (
                        <span className="badge badge-unmodified flex items-center gap-1" title="Not modified in this app yet">
                          <Circle size={10} /> Unmodified
                        </span>
                      )}

                      {batchMatches[file.file_path] && (
                        <span className="badge badge-identified flex items-center gap-1" style={{ borderColor: 'var(--accent-cyan)', color: 'var(--accent-cyan)', background: 'rgba(6, 182, 212, 0.1)' }}>
                          <Sparkles size={10} /> Match Ready
                        </span>
                      )}

                      {file.tags.title ? (
                        <span className="badge badge-identified">Identified</span>
                      ) : (
                        <span className="badge badge-unidentified">Missing Tags</span>
                      )}
                      
                      {file.tags.synced_lyrics ? (
                        <span className="badge badge-lyrics">Synced Lyrics</span>
                      ) : file.tags.lyrics ? (
                        <span className="badge badge-no-lyrics">Plain Lyrics</span>
                      ) : null}
                    </div>

                    <div onClick={(e) => e.stopPropagation()} className="flex items-center gap-1">
                      {batchMatches[file.file_path] ? (
                        <button 
                          className="btn-primary text-xs"
                          style={{ padding: '0.25rem 0.5rem', background: 'linear-gradient(135deg, var(--accent-cyan), var(--accent-primary))', boxShadow: 'none' }}
                          onClick={() => {
                            setOriginalMeta({ ...file.tags });
                            setProposedMeta(batchMatches[file.file_path]);
                            setSelectedFile(file);
                            setShowDiffModal(true);
                          }}
                        >
                          Review
                        </button>
                      ) : (
                        <button 
                          className="btn-secondary text-xs"
                          style={{ padding: '0.25rem 0.5rem' }}
                          onClick={() => autoIdentify(file)}
                        >
                          Auto Match
                        </button>
                      )}
                      <button
                        className="btn-icon-danger"
                        disabled={isDeleting}
                        onClick={() => requestDeleteFiles(
                          [file.file_path],
                          'Delete Audio File?',
                          `Permanently delete "${file.file_name}" from disk?`
                        )}
                        title={`Delete ${file.file_name}`}
                      >
                        <Trash2 size={12} />
                      </button>
                    </div>
                  </div>
                  );
                })}
              </div>
            )}
          </div>
        </section>

        {/* RIGHT PANEL - DETAIL EDITOR OR TAB CONTENT */}
        <section className="right-panel glass-panel">
          
          {activeTab === 'organizer' && (
            showDiffModal && proposedMeta ? (
              /* === INLINE DIFF / VERIFY PANEL — replaces editor when auto-match completes === */
              <div className="diff-inline-panel">
                <div className="details-header" style={{ marginBottom: '0.75rem' }}>
                  <div className="flex flex-col min-w-0">
                    <span>Verify Proposed Metadata</span>
                    <span className="text-xxs text-muted truncate">{selectedFile?.file_name}</span>
                  </div>
                  <span className="text-muted text-xs">{selectedFile?.format}</span>
                </div>
                {proposedMeta.sources_used && proposedMeta.sources_used.length > 0 && (
                  <div className="flex flex-wrap gap-1 mb-2">
                    <span className="text-xxs text-muted flex items-center mr-1">Tiers:</span>
                    {proposedMeta.sources_used.map((src, i) => (
                      <span key={i} className="badge badge-identified" style={{ fontSize: '0.65rem', padding: '0.15rem 0.4rem' }}>
                        ✓ {src}
                      </span>
                    ))}
                  </div>
                )}
                <p className="text-xs text-secondary mb-3">Harmonized across multiple metadata sources. Select which fields to apply.</p>

                <div className="diff-grid">
                  {/* Cover Art */}
                  {proposedMeta.cover_url && (
                    <div className="diff-row">
                      <label>Artwork</label>
                      <span className="diff-value-old">No Cover / Current Cover</span>
                      <span className="diff-value-new flex items-center gap-2">
                        <img src={proposedMeta.cover_url} alt="Proposed Cover" style={{ width: '40px', height: '40px', borderRadius: '4px', objectFit: 'cover' }} />
                        High-Res Link Found
                      </span>
                      <input type="checkbox" defaultChecked id="diff-check-cover_url" />
                    </div>
                  )}
                  {[
                    { label: 'Title', key: 'title' },
                    { label: 'Artist', key: 'artist' },
                    { label: 'Album', key: 'album' },
                    { label: 'Album Artist', key: 'album_artist' },
                    { label: 'Year', key: 'year' },
                    { label: 'Genre', key: 'genre' },
                    { label: 'Track #', key: 'track_number' },
                    { label: 'Disc #', key: 'disc_number' },
                    { label: 'BPM', key: 'bpm' },
                    { label: 'Key', key: 'key' }
                  ].map(field => {
                    const oldValRaw = originalMeta?.[field.key];
                    const newValRaw = proposedMeta[field.key];
                    const oldValStr = oldValRaw !== undefined && oldValRaw !== null && oldValRaw !== '' ? String(oldValRaw) : '';
                    const newValStr = newValRaw !== undefined && newValRaw !== null && newValRaw !== '' ? String(newValRaw) : '';
                    const hasChange = oldValStr !== newValStr;
                    const shouldCheck = hasChange && newValStr !== '';
                    return (
                      <div key={field.key} className="diff-row" style={!hasChange ? { opacity: 0.5 } : {}}>
                        <label>{field.label}</label>
                        <span className="diff-value-old">{oldValStr || '<empty>'}</span>
                        <span className="diff-value-new">{newValStr || '<empty>'}</span>
                        <input type="checkbox" defaultChecked={shouldCheck} id={`diff-check-${field.key}`} />
                      </div>
                    );
                  })}
                  {proposedMeta.lyrics && (
                    <div className="diff-row">
                      <label>Lyrics</label>
                      <span className="diff-value-old">{originalMeta?.lyrics ? 'Lyrics present' : '<empty>'}</span>
                      <span className="diff-value-new">{proposedMeta.synced_lyrics ? 'Synced LRC found' : 'Plain Text found'}</span>
                      <input type="checkbox" defaultChecked id="diff-check-lyrics" />
                    </div>
                  )}
                  <div className="diff-row" style={{ background: 'rgba(91, 95, 199, 0.12)', borderRadius: '6px' }}>
                    <label style={{ color: 'var(--accent-cyan)', fontWeight: 600 }}>Rename File</label>
                    <span className="diff-value-old" style={{ fontSize: '0.8rem' }}>{selectedFile?.file_name}</span>
                    <span className="diff-value-new" style={{ color: 'var(--accent-success)', fontWeight: 600, fontSize: '0.8rem' }}>
                      {(() => {
                        const ext = selectedFile?.format?.toLowerCase() || 'mp3';
                        const cleanArtist = toCleanEnglishFilename(proposedMeta.artist || '');
                        const cleanTitle = toCleanEnglishFilename(proposedMeta.title || '');
                        if (cleanArtist && cleanTitle) {
                          return `${cleanArtist} - ${cleanTitle}.${ext}`;
                        }
                        return cleanTitle ? `${cleanTitle}.${ext}` : selectedFile?.file_name;
                      })()}
                    </span>
                    <input type="checkbox" defaultChecked id="diff-check-rename_file" />
                  </div>
                </div>

                <div className="modal-actions" style={{ marginTop: '1rem', flexShrink: 0 }}>
                  <button className="btn-secondary" onClick={() => { setShowDiffModal(false); setProposedMeta(null); }}>
                    Discard
                  </button>
                  <button
                    className="btn-primary"
                    disabled={isSaving}
                    onClick={() => {
                      const mergedMeta = { ...proposedMeta };
                      ['title','artist','album','album_artist','year','genre','track_number','disc_number','bpm','key'].forEach(k => {
                        const el = document.getElementById(`diff-check-${k}`);
                        if (el && !el.checked) mergedMeta[k] = originalMeta?.[k] || '';
                      });
                      const lyricsCheck = document.getElementById('diff-check-lyrics');
                      if (lyricsCheck && !lyricsCheck.checked) {
                        mergedMeta.lyrics = originalMeta?.lyrics || '';
                        mergedMeta.synced_lyrics = originalMeta?.synced_lyrics || '';
                      }
                      const coverCheck = document.getElementById('diff-check-cover_url');
                      const coverUrlToSave = (!coverCheck || coverCheck.checked) ? proposedMeta.cover_url : null;
                      const renameCheck = document.getElementById('diff-check-rename_file');
                      const doRename = renameCheck ? renameCheck.checked : true;
                      saveTags(mergedMeta, coverUrlToSave, doRename, "{artist} - {title}");
                    }}
                  >
                    {isSaving ? <RefreshCw className="animate-spin" size={16} /> : null}
                    {isSaving ? 'Applying...' : 'Apply Selected Tags'}
                  </button>
                </div>
              </div>
            ) : selectedFile ? (
              <div>
                <div className="details-header">
                  <span>Track Details</span>
                  <div className="flex items-center gap-2">
                    <button
                      className="btn-xs"
                      onClick={() => playTrack(selectedFile)}
                      title={playingFile?.file_path === selectedFile.file_path && isPlaying ? 'Pause track' : 'Play track'}
                    >
                      {playingFile?.file_path === selectedFile.file_path && isPlaying ? <Pause size={11} /> : <Play size={11} />}
                      {playingFile?.file_path === selectedFile.file_path && isPlaying ? 'Pause' : 'Play'}
                    </button>
                    <span className="text-muted text-xs">{selectedFile.format}</span>
                  </div>
                </div>

                {/* Cover art preview */}
                <div className="cover-wrapper">
                  {editedMeta?.has_cover ? (
                    <div className="cover-placeholder text-center">
                      <ImageIcon size={32} className="text-muted" />
                      <span>Cover Embedded</span>
                    </div>
                  ) : (
                    <div className="cover-placeholder text-center">
                      <ImageIcon size={32} />
                      <span>No Cover Art</span>
                    </div>
                  )}
                </div>

                {/* Editable File Name */}
                <div className="meta-field mb-4">
                  <div className="flex items-center justify-between gap-2">
                    <label>File Name</label>
                    <button
                      type="button"
                      className="btn-xs"
                      disabled={!editedMeta?.artist?.trim() || !editedMeta?.title?.trim()}
                      onClick={() => {
                        const cleanArtist = toCleanEnglishFilename(editedMeta.artist || '');
                        const cleanTitle = toCleanEnglishFilename(editedMeta.title || '');
                        if (cleanArtist && cleanTitle) {
                          setEditedFileStem(`${cleanArtist} - ${cleanTitle}`);
                        } else if (cleanTitle) {
                          setEditedFileStem(cleanTitle);
                        }
                      }}
                      title="Set filename from Artist - Title"
                    >
                      From Artist - Title
                    </button>
                  </div>
                  <div className="filename-input-group">
                    <input
                      type="text"
                      className="detail-input flex-1"
                      value={editedFileStem}
                      onChange={(e) => setEditedFileStem(e.target.value)}
                      placeholder="Enter file name (without extension)"
                    />
                    {splitFileName(selectedFile.file_name).ext && (
                      <span className="filename-ext-badge">{splitFileName(selectedFile.file_name).ext}</span>
                    )}
                  </div>
                  <span className="file-path-sub" title={selectedFile.file_path}>
                    {selectedFile.file_path.replace(/[\\/][^\\/]+$/, '')}
                  </span>
                </div>

                {/* Edit Form */}
                <div className="meta-grid">
                  <div className="meta-field">
                    <label>Title</label>
                    <input 
                      type="text" 
                      className="detail-input"
                      value={editedMeta?.title || ''}
                      onChange={(e) => handleFieldChange('title', e.target.value)}
                    />
                  </div>
                  <div className="meta-field">
                    <label>Artist</label>
                    <input 
                      type="text" 
                      className="detail-input"
                      value={editedMeta?.artist || ''}
                      onChange={(e) => handleFieldChange('artist', e.target.value)}
                    />
                  </div>
                  <div className="meta-field">
                    <label>Album</label>
                    <input 
                      type="text" 
                      className="detail-input"
                      value={editedMeta?.album || ''}
                      onChange={(e) => handleFieldChange('album', e.target.value)}
                    />
                  </div>
                  <div className="meta-field">
                    <label>Album Artist</label>
                    <input 
                      type="text" 
                      className="detail-input"
                      value={editedMeta?.album_artist || ''}
                      onChange={(e) => handleFieldChange('album_artist', e.target.value)}
                    />
                  </div>
                  <div className="meta-field">
                    <label>Year</label>
                    <input 
                      type="text" 
                      className="detail-input"
                      value={editedMeta?.year || ''}
                      onChange={(e) => handleFieldChange('year', e.target.value)}
                    />
                  </div>
                  <div className="meta-field">
                    <label>Genre</label>
                    <input 
                      type="text" 
                      className="detail-input"
                      value={editedMeta?.genre || ''}
                      onChange={(e) => handleFieldChange('genre', e.target.value)}
                    />
                  </div>
                  <div className="meta-field">
                    <label>Track Number</label>
                    <input 
                      type="text" 
                      className="detail-input"
                      value={editedMeta?.track_number || ''}
                      onChange={(e) => handleFieldChange('track_number', e.target.value)}
                    />
                  </div>
                  <div className="meta-field">
                    <label>Disc Number</label>
                    <input 
                      type="text" 
                      className="detail-input"
                      value={editedMeta?.disc_number || '1'}
                      onChange={(e) => handleFieldChange('disc_number', e.target.value)}
                    />
                  </div>
                </div>

                {/* Automatic API Auto-Check Card */}
                <div className="autocheck-card mb-4">
                  <div className="flex items-center justify-between gap-2 flex-wrap">
                    <label className="flex items-center gap-2 text-xs font-semibold cursor-pointer">
                      <input
                        type="checkbox"
                        checked={autoCheckOnEdit}
                        onChange={(e) => {
                          const next = e.target.checked;
                          setAutoCheckOnEdit(next);
                          localStorage.setItem('autoCheckOnEdit', String(next));
                          if (!next) cancelPendingAutoCheck();
                        }}
                      />
                      <span>Auto-check API after manual edits</span>
                    </label>
                    <button
                      type="button"
                      className="btn-xs"
                      disabled={isAutoChecking || (!editedMeta?.title?.trim() && !editedMeta?.artist?.trim())}
                      onClick={() => runManualAutoCheck(selectedFile, editedMeta)}
                    >
                      <RefreshCw size={11} className={isAutoChecking ? 'animate-spin' : ''} />
                      {isAutoChecking ? 'Checking...' : 'Check Now'}
                    </button>
                  </div>

                  {isAutoChecking && (
                    <div className="flex items-center gap-2 text-xs text-secondary">
                      <RefreshCw size={13} className="animate-spin text-success" />
                      <span className="truncate">
                        Checking APIs for &ldquo;{editedMeta?.artist ? `${editedMeta.artist} - ` : ''}{editedMeta?.title || selectedFile.file_name}&rdquo;...
                      </span>
                    </div>
                  )}

                  {!isAutoChecking && autoCheckError && (
                    <div className="text-xs text-error">{autoCheckError}</div>
                  )}

                  {!isAutoChecking && autoCheckResult && (() => {
                    const checkFields = [
                      { key: 'title', label: 'Title' },
                      { key: 'artist', label: 'Artist' },
                      { key: 'album', label: 'Album' },
                      { key: 'album_artist', label: 'Album Artist' },
                      { key: 'year', label: 'Year' },
                      { key: 'genre', label: 'Genre' },
                      { key: 'track_number', label: 'Track #' },
                      { key: 'disc_number', label: 'Disc #' },
                    ];
                    const diffs = checkFields.filter(f => {
                      const nextVal = String(autoCheckResult[f.key] ?? '').trim();
                      const curVal = String(editedMeta?.[f.key] ?? '').trim();
                      return nextVal && nextVal !== curVal;
                    });
                    const hasNewLyrics = Boolean(autoCheckResult.lyrics && autoCheckResult.lyrics !== editedMeta?.lyrics);
                    const hasNewCover = Boolean(autoCheckResult.cover_url);

                    return (
                      <div className="flex flex-col gap-2">
                        {autoCheckResult.sources_used && autoCheckResult.sources_used.length > 0 && (
                          <div className="flex flex-wrap gap-1 items-center">
                            <span className="text-xxs text-muted mr-1">API Match:</span>
                            {autoCheckResult.sources_used.map((src, i) => (
                              <span key={i} className="badge badge-identified" style={{ fontSize: '0.62rem', padding: '0.1rem 0.35rem' }}>
                                ✓ {src}
                              </span>
                            ))}
                          </div>
                        )}

                        {hasNewCover && (
                          <div className="flex items-center gap-2 text-xs text-secondary">
                            <img
                              src={autoCheckResult.cover_url}
                              alt="API Cover"
                              style={{ width: '36px', height: '36px', borderRadius: '4px', objectFit: 'cover' }}
                            />
                            <span>High-res cover art found</span>
                          </div>
                        )}

                        {diffs.length > 0 || hasNewLyrics ? (
                          <div className="autocheck-diff-list">
                            {diffs.map(f => (
                              <div key={f.key} className="autocheck-diff-item">
                                <span className="text-muted font-semibold">{f.label}</span>
                                <span className="text-success truncate" title={String(autoCheckResult[f.key])}>
                                  {String(autoCheckResult[f.key])}
                                </span>
                              </div>
                            ))}
                            {hasNewLyrics && (
                              <div className="autocheck-diff-item">
                                <span className="text-muted font-semibold">Lyrics</span>
                                <span className="text-success">
                                  {autoCheckResult.synced_lyrics ? 'Synced LRC available' : 'Plain lyrics available'}
                                </span>
                              </div>
                            )}
                          </div>
                        ) : (
                          <div className="text-xs text-success">All checked text fields match API results.</div>
                        )}

                        <div className="flex items-center gap-2 flex-wrap">
                          <button
                            type="button"
                            className="btn-primary text-xs"
                            style={{ padding: '0.35rem 0.7rem' }}
                            onClick={() => {
                              const next = { ...editedMeta };
                              ['title', 'artist', 'album', 'album_artist', 'year', 'genre', 'track_number', 'disc_number', 'lyrics', 'synced_lyrics', 'cover_url', 'bpm', 'key'].forEach(k => {
                                if (autoCheckResult[k] !== undefined && autoCheckResult[k] !== null && autoCheckResult[k] !== '') {
                                  next[k] = autoCheckResult[k];
                                }
                              });
                              setEditedMeta(next);
                              setAutoCheckResult(null);
                              showStatus('Applied API suggestions to editor — click Save Changes to write to disk', 'success');
                            }}
                          >
                            Apply Suggestions to Form
                          </button>
                          <button
                            type="button"
                            className="btn-secondary text-xs"
                            style={{ padding: '0.35rem 0.7rem' }}
                            onClick={() => {
                              setOriginalMeta({ ...editedMeta });
                              setProposedMeta(autoCheckResult);
                              setShowDiffModal(true);
                            }}
                          >
                            Review Diff
                          </button>
                          <button
                            type="button"
                            className="btn-xs"
                            onClick={() => setAutoCheckResult(null)}
                          >
                            Dismiss
                          </button>
                        </div>
                      </div>
                    );
                  })()}
                </div>

                {/* Lyrics Section */}
                <div className="mb-4">
                  <div className="lyrics-tabs">
                    <button 
                      className={`lyrics-tab-btn ${lyricsTab === 'plain' ? 'active' : ''}`}
                      onClick={() => setLyricsTab('plain')}
                    >
                      Plain Lyrics
                    </button>
                    <button 
                      className={`lyrics-tab-btn ${lyricsTab === 'synced' ? 'active' : ''}`}
                      onClick={() => setLyricsTab('synced')}
                    >
                      Synced (LRC)
                    </button>
                  </div>

                  {lyricsTab === 'plain' ? (
                    <textarea 
                      className="textarea-lyrics"
                      placeholder="Paste plain lyrics text here..."
                      value={editedMeta?.lyrics || ''}
                      onChange={(e) => handleFieldChange('lyrics', e.target.value)}
                    />
                  ) : (
                    <div>
                      <textarea 
                        className="textarea-lyrics font-mono"
                        placeholder="[00:12.34]Synced lyric lines..."
                        value={editedMeta?.synced_lyrics || ''}
                        onChange={(e) => handleFieldChange('synced_lyrics', e.target.value)}
                      />
                      {editedMeta?.synced_lyrics && (
                        <div className="synced-lyrics-list mt-2">
                          {parseLrcText(editedMeta.synced_lyrics).map((line, idx) => (
                            <div key={idx} className="synced-line">
                              <span className="synced-time">{line.time}</span>
                              <span className="synced-text">{line.text}</span>
                            </div>
                          ))}
                        </div>
                      )}
                    </div>
                  )}
                </div>

                {/* Organization Sub-Panel */}
                <div className="glass-panel p-4 mb-4">
                  <div className="flex items-center justify-between mb-2">
                    <label className="text-sm font-semibold flex items-center gap-2 cursor-pointer">
                      <input 
                        type="checkbox" 
                        checked={organizeEnabled} 
                        onChange={(e) => setOrganizeEnabled(e.target.checked)}
                      />
                      Enable File Organization
                    </label>
                  </div>
                  {organizeEnabled && (
                    <div className="flex flex-col gap-2 mt-2">
                      <label className="text-xs">Rename Pattern</label>
                      <input 
                        type="text" 
                        className="detail-input text-xs" 
                        value={organizePattern}
                        onChange={(e) => setOrganizePattern(e.target.value)}
                      />
                      <label className="text-xs">Output Base Directory (leave empty to keep same)</label>
                      <input 
                        type="text" 
                        className="detail-input text-xs" 
                        placeholder="e.g. D:\OrganizedMusic"
                        value={customOutDir}
                        onChange={(e) => setCustomOutDir(e.target.value)}
                      />
                    </div>
                  )}
                </div>

                {/* Manual Search Overrides */}
                <div className="flex gap-2 mb-4">
                  <input 
                    type="text" 
                    className="detail-input text-xs"
                    placeholder="Manual Search (e.g. Linkin Park Numb)"
                    value={manualSearchQuery}
                    onChange={(e) => setManualSearchQuery(e.target.value)}
                  />
                  <button 
                    className="btn-secondary text-xs flex items-center gap-1"
                    disabled={isIdentifying}
                    onClick={() => autoIdentify(selectedFile, manualSearchQuery)}
                  >
                    <Search size={12} /> Search
                  </button>
                </div>

                {/* Actions */}
                <div className="flex gap-2">
                  <button 
                    className="btn-primary flex-1"
                    disabled={isSaving}
                    onClick={() => saveTags(editedMeta)}
                  >
                    {isSaving ? <RefreshCw className="animate-spin" size={16} /> : <Save size={16} />}
                    {isSaving ? 'Saving...' : 'Save Changes'}
                  </button>
                  <button
                    className="btn-danger"
                    disabled={isDeleting || isSaving}
                    onClick={() => requestDeleteFiles(
                      [selectedFile.file_path],
                      'Delete Audio File?',
                      `Permanently delete "${selectedFile.file_name}" from disk?`
                    )}
                    title="Delete this file from disk"
                  >
                    <Trash2 size={15} /> Delete
                  </button>
                </div>
              </div>
            ) : (
              <div className="text-center p-4 text-muted">
                <Music size={48} className="mb-4 mx-auto" />
                <p>Select a track from the scanner list to preview and edit its metadata.</p>
              </div>
            )
          )}


          {activeTab === 'transcoder' && (
            <div className="transcoder-grid">
              <div className="details-header">Audio Transcoder</div>
              
              <p className="text-sm text-secondary">
                Convert audio formats lossy or lossless. Select tracks in the organizer, configure the target codec below, and transcode.
              </p>

              {/* Target Formats */}
              <div className="transcoder-controls">
                <div className="meta-field">
                  <label>Target Format</label>
                  <select 
                    className="detail-input"
                    value={targetFormat}
                    onChange={(e) => setTargetFormat(e.target.value)}
                  >
                    <option value="mp3">MP3 (Lossy)</option>
                    <option value="m4a">M4A (AAC - Lossy)</option>
                    <option value="flac">FLAC (Lossless)</option>
                    <option value="wav">WAV (PCM - Uncompressed)</option>
                    <option value="ogg">OGG (Vorbis)</option>
                  </select>
                </div>
                
                {['mp3', 'm4a', 'ogg'].includes(targetFormat) && (
                  <div className="meta-field">
                    <label>Target Bitrate</label>
                    <select 
                      className="detail-input"
                      value={targetBitrate}
                      onChange={(e) => setTargetBitrate(e.target.value)}
                    >
                      <option value="320k">320 kbps (High)</option>
                      <option value="256k">256 kbps (Medium-High)</option>
                      <option value="192k">192 kbps (Medium)</option>
                      <option value="128k">128 kbps (Standard)</option>
                    </select>
                  </div>
                )}
              </div>

              <label className="text-sm flex items-center gap-2 cursor-pointer">
                <input 
                  type="checkbox" 
                  checked={deleteSource}
                  onChange={(e) => setDeleteSource(e.target.checked)}
                />
                Delete original file after successful conversion
              </label>

              {/* Scanned files checklist */}
              <div>
                <label className="text-xs font-semibold text-secondary block mb-2">SELECT FILES TO CONVERT:</label>
                <div className="transcoder-file-list">
                  {files.map(file => (
                    <label key={file.file_path}>
                      <input 
                        type="checkbox"
                        checked={selectedTranscodeFiles.includes(file.file_path)}
                        onChange={() => handleToggleTranscodeSelect(file.file_path)}
                      />
                      <span className="truncate flex-1">{file.file_name}</span>
                      {transcodeProgress[file.file_path] && (
                        <span className={`badge text-xs ml-auto ${
                          transcodeProgress[file.file_path] === 'done' ? 'badge-identified' : 
                          transcodeProgress[file.file_path] === 'failed' ? 'badge-unidentified' : 'badge-no-lyrics'
                        }`}>
                          {transcodeProgress[file.file_path]}
                        </span>
                      )}
                    </label>
                  ))}
                </div>
              </div>

              <button 
                className="btn-primary"
                onClick={handleTranscodeBatch}
                style={{ alignSelf: 'flex-start' }}
              >
                <Cpu size={16} /> Convert Selected Files
              </button>
            </div>
          )}

          {activeTab === 'settings' && (
            <div className="gemini-settings">
              <div className="details-header" style={{ marginBottom: '0.25rem' }}>
                <span>Application Settings</span>
                <button
                  className="btn-xs"
                  onClick={fetchProviderStatuses}
                  disabled={isLoadingProviders}
                  title="Refresh live API key & binary readiness from backend"
                >
                  <RefreshCw size={11} className={isLoadingProviders ? 'animate-spin' : ''} />
                  {isLoadingProviders ? 'Checking...' : 'Refresh Status'}
                </button>
              </div>

              {/* Segmented Sub-Tabs */}
              <div className="settings-subtabs">
                <button
                  className={`settings-subtab ${settingsSubTab === 'pipeline' ? 'active' : ''}`}
                  onClick={() => setSettingsSubTab('pipeline')}
                >
                  <Sliders size={14} /> APIs & Pipeline
                </button>
                <button
                  className={`settings-subtab ${settingsSubTab === 'ai' ? 'active' : ''}`}
                  onClick={() => setSettingsSubTab('ai')}
                >
                  <Sparkles size={14} /> AI Models
                </button>
                <button
                  className={`settings-subtab ${settingsSubTab === 'organization' ? 'active' : ''}`}
                  onClick={() => setSettingsSubTab('organization')}
                >
                  <FolderCog size={14} /> Organization
                </button>
              </div>

              {/* ── SUB-TAB 1: APIS & PIPELINE ── */}
              {settingsSubTab === 'pipeline' && (() => {
                const enabledSteps = pipelineOrder.filter(s => s.enabled);
                const readyCount = enabledSteps.filter(s => providerStatuses[s.id]?.status === 'ready').length;
                const publicCount = enabledSteps.filter(s => providerStatuses[s.id]?.status === 'public_fallback').length;
                const missingCount = enabledSteps.filter(s => {
                  const st = providerStatuses[s.id]?.status;
                  return st === 'missing_key' || st === 'missing_binary';
                }).length;
                const geminiAggStatus = providerStatuses.gemini_final_aggregator;

                const statusLabelMap = {
                  ready: 'Ready',
                  public_fallback: 'Public Key',
                  missing_key: 'Missing Key',
                  missing_binary: 'Missing fpcalc',
                };

                return (
                  <div className="flex flex-col gap-4">
                    {/* Live API Readiness Summary */}
                    <div className="settings-summary-bar">
                      <div className="flex items-center gap-2 flex-wrap">
                        <span className="summary-chip">{enabledSteps.length} Active</span>
                        <span className="provider-status-pill ready">{readyCount} Ready</span>
                        {publicCount > 0 && (
                          <span className="provider-status-pill public_fallback">{publicCount} Public Key</span>
                        )}
                        {missingCount > 0 && (
                          <span className="provider-status-pill missing_key">{missingCount} Needs Setup</span>
                        )}
                      </div>
                      <span className="text-xxs text-muted">Keys loaded from backend/.env</span>
                    </div>

                    {/* Preset Pipeline Tiers */}
                    <div className="settings-card">
                      <div className="settings-card-title">Pipeline Presets</div>
                      <div className="text-xs text-secondary mb-3">
                        Quick-load a pre-configured pipeline, then customize priority or individual APIs below.
                      </div>
                      <div className="preset-tiers-grid">
                        {PIPELINE_PRESETS.map(preset => {
                          const activeIds = pipelineOrder.filter(s => s.enabled).map(s => s.id);
                          const presetIds = preset.steps.filter(s => s.enabled).map(s => s.id);
                          const isActive = JSON.stringify([...activeIds].sort()) === JSON.stringify([...presetIds].sort())
                                        && useGeminiFinal === preset.geminiEnabled;
                          return (
                            <div
                              key={preset.id}
                              className={`preset-tier-card ${isActive ? 'active' : ''}`}
                              style={{
                                '--preset-color': preset.color,
                                '--preset-glow': preset.glowColor,
                                borderColor: isActive ? preset.color : 'rgba(255,255,255,0.08)',
                                boxShadow: isActive ? `0 0 18px ${preset.glowColor}` : 'none',
                              }}
                              onClick={() => {
                                const newOrder = preset.steps.map(s => ({ ...s }));
                                setPipelineOrder(newOrder);
                                localStorage.setItem('pipelineOrder', JSON.stringify(newOrder));
                                setUseGeminiFinal(preset.geminiEnabled);
                                localStorage.setItem('useGeminiFinal', preset.geminiEnabled);
                              }}
                            >
                              <div className="preset-tier-header">
                                <span className="preset-tier-name">{preset.name}</span>
                                {preset.recommended && <span className="preset-tier-badge" style={{ background: preset.color }}>{preset.badge}</span>}
                              </div>
                              {!preset.recommended && (
                                <span className="preset-tier-subbadge" style={{ color: preset.color }}>{preset.badge}</span>
                              )}
                              <p className="preset-tier-desc">{preset.desc}</p>
                              <div className="preset-tier-steps">
                                {preset.steps.filter(s => s.enabled).map(s => (
                                  <span key={s.id} className={`preset-step-tag tier-${PIPELINE_STEP_META[s.id]?.tier || 'free'}`}>
                                    {PIPELINE_STEP_META[s.id]?.label.split(' ')[0]}
                                  </span>
                                ))}
                              </div>
                            </div>
                          );
                        })}
                      </div>
                    </div>

                    {/* Data Processing Pipeline with Live Provider Readiness */}
                    <div className="settings-card">
                      <div className="settings-card-title">API Providers & Priority Order</div>
                      <div className="text-xs text-secondary mb-3 flex items-center gap-2 flex-wrap">
                        <span>Higher priority runs first. Live status reflects configured credentials:</span>
                        <span className="provider-status-pill ready">Ready</span>
                        <span className="provider-status-pill public_fallback">Public Key</span>
                        <span className="provider-status-pill missing_key">Missing Key</span>
                      </div>

                      <div className="flex flex-col gap-2 mb-4">
                        {pipelineOrder.map((step, idx) => {
                          const meta = PIPELINE_STEP_META[step.id] || { label: step.id, tier: 'free', desc: '' };
                          const pStatus = providerStatuses[step.id];
                          const statusKey = pStatus?.status || 'ready';
                          const statusBorderMap = {
                            ready: '#10b981',
                            public_fallback: '#06b6d4',
                            missing_key: '#f59e0b',
                            missing_binary: '#f43f5e',
                          };
                          const borderColor = step.enabled ? (statusBorderMap[statusKey] || '#6b7280') : 'rgba(255,255,255,0.08)';

                          return (
                            <div
                              key={step.id}
                              className={`pipeline-step-row ${!step.enabled ? 'disabled' : ''}`}
                              style={{ borderLeft: `3px solid ${borderColor}`, alignItems: 'flex-start' }}
                            >
                              <label className="flex items-start gap-3 cursor-pointer flex-grow min-w-0">
                                <input
                                  type="checkbox"
                                  style={{ marginTop: '0.2rem' }}
                                  checked={step.enabled}
                                  onChange={() => togglePipelineStep(step.id)}
                                />
                                <div className="flex flex-col min-w-0 gap-1">
                                  <div className="flex items-center gap-2 flex-wrap">
                                    <span className="text-sm font-medium" style={{ color: step.enabled ? '#f0f0f0' : '#666' }}>
                                      <span className="text-muted text-xs font-mono" style={{ marginRight: '0.35rem' }}>{(idx + 1).toString().padStart(2, '0')}.</span>
                                      {pStatus?.name || meta.label}
                                    </span>
                                    {pStatus?.category && (
                                      <span className="provider-cat-badge">{pStatus.category}</span>
                                    )}
                                    {pStatus && (
                                      <span className={`provider-status-pill ${statusKey}`} title={pStatus.note}>
                                        {statusLabelMap[statusKey] || statusKey}
                                      </span>
                                    )}
                                  </div>

                                  <span className="text-xxs" style={{ color: step.enabled ? '#9ca3af' : '#555' }}>
                                    {pStatus?.note || meta.desc}
                                  </span>

                                  {pStatus?.provides && pStatus.provides.length > 0 && (
                                    <div className="flex items-center gap-1 flex-wrap">
                                      {pStatus.provides.map(tag => (
                                        <span key={tag} className="provider-provides-tag">{tag}</span>
                                      ))}
                                      {(statusKey === 'missing_key') && pStatus.env_vars?.length > 0 && (
                                        <span className="text-xxs" style={{ color: '#fbbf24' }}>
                                          · Env: <code>{pStatus.env_vars.join(', ')}</code>
                                        </span>
                                      )}
                                    </div>
                                  )}
                                </div>
                              </label>

                              <div className="flex gap-1 flex-shrink-0">
                                <button
                                  className="p-1 rounded hover:bg-neutral-800 text-secondary hover:text-primary transition-colors disabled:opacity-20"
                                  disabled={idx === 0}
                                  onClick={() => movePipelineStep(idx, 'up')}
                                  title="Move Up"
                                >
                                  <ArrowUp size={13} />
                                </button>
                                <button
                                  className="p-1 rounded hover:bg-neutral-800 text-secondary hover:text-primary transition-colors disabled:opacity-20"
                                  disabled={idx === pipelineOrder.length - 1}
                                  onClick={() => movePipelineStep(idx, 'down')}
                                  title="Move Down"
                                >
                                  <ArrowDown size={13} />
                                </button>
                              </div>
                            </div>
                          );
                        })}
                      </div>

                      <div className="border-t border-[var(--border-light)] pt-3 mt-2">
                        <label className="flex flex-col gap-1 cursor-pointer">
                          <div className="flex items-center justify-between gap-2">
                            <div className="flex items-center gap-2">
                              <input
                                type="checkbox"
                                checked={useGeminiFinal}
                                onChange={(e) => {
                                  setUseGeminiFinal(e.target.checked);
                                  localStorage.setItem('useGeminiFinal', e.target.checked);
                                }}
                              />
                              <span className="text-sm font-semibold" style={{ color: '#c084fc' }}>✦ Gemini Final Aggregator</span>
                            </div>
                            {geminiAggStatus && (
                              <span className={`provider-status-pill ${geminiAggStatus.status}`}>
                                {statusLabelMap[geminiAggStatus.status] || geminiAggStatus.status}
                              </span>
                            )}
                          </div>
                          <span className="text-xs text-secondary ml-6">
                            Sends all harvested metadata to Gemini for final conflict resolution and cleanup.
                          </span>
                        </label>
                      </div>
                    </div>
                  </div>
                );
              })()}

              {/* ── SUB-TAB 2: AI MODELS ── */}
              {settingsSubTab === 'ai' && (() => {
                const chosenModelName = selectedAvailableModel || geminiModels[0]?.name || '';
                const chosenModelObj = geminiModels.find(m => m.name === chosenModelName);
                return (
                <div className="flex flex-col gap-4">
                  <div className="settings-summary-bar">
                    <div className="flex items-center gap-2 flex-wrap">
                      <span className="text-sm font-semibold">Google Gemini AI</span>
                      <span className={`badge ${apiKeyStatus === 'configured' ? 'badge-identified' : 'badge-unidentified'}`}>
                        {apiKeyStatus === 'configured' ? '✓ GEMINI_API_KEY Configured' : '⚠ GEMINI_API_KEY Missing'}
                      </span>
                    </div>
                    <div className="flex items-center gap-2">
                      <button
                        className="btn-xs"
                        onClick={handleResetGeminiDefaults}
                        title="Reset fallback priority to current Gemini API defaults (3.8, 3.5, flash-lite)"
                      >
                        Reset Defaults
                      </button>
                      <button
                        className="btn-xs"
                        onClick={fetchGeminiModels}
                        disabled={isLoadingModels}
                        title="Reload available Gemini models from backend"
                      >
                        <RefreshCw size={11} className={isLoadingModels ? 'animate-spin' : ''} />
                        {isLoadingModels ? 'Loading...' : 'Refresh Models'}
                      </button>
                    </div>
                  </div>

                  {/* Available Models Dropdown Selector */}
                  <div className="settings-card">
                    <div className="settings-card-title">Choose From Available Models</div>
                    <div className="text-xs text-secondary mb-2">
                      Select any Gemini model returned by the API and add it to your priority list or promote it to #1.
                    </div>
                    <div className="model-select-row">
                      <select
                        value={chosenModelName}
                        onChange={(e) => setSelectedAvailableModel(e.target.value)}
                        disabled={geminiModels.length === 0}
                      >
                        {geminiModels.length === 0 ? (
                          <option value="">No models loaded</option>
                        ) : (
                          geminiModels.map(m => {
                            const inList = geminiFallbackModels.includes(m.name);
                            const shortId = m.name.replace('models/', '');
                            return (
                              <option key={m.name} value={m.name}>
                                {m.display_name} — {shortId}{inList ? ' (in list)' : ''}
                              </option>
                            );
                          })
                        )}
                      </select>
                      <button
                        className="btn-primary"
                        style={{ whiteSpace: 'nowrap', padding: '0.48rem 0.85rem' }}
                        disabled={!chosenModelName || geminiFallbackModels.includes(chosenModelName)}
                        onClick={() => {
                          if (!chosenModelName) return;
                          if (!geminiFallbackModels.includes(chosenModelName)) {
                            handleUpdateFallbackModels([...geminiFallbackModels, chosenModelName]);
                          }
                        }}
                      >
                        + Add
                      </button>
                      <button
                        className="btn-secondary"
                        style={{ whiteSpace: 'nowrap', padding: '0.48rem 0.85rem' }}
                        disabled={!chosenModelName || geminiFallbackModels[0] === chosenModelName}
                        onClick={() => {
                          if (!chosenModelName) return;
                          const next = [chosenModelName, ...geminiFallbackModels.filter(m => m !== chosenModelName)];
                          handleUpdateFallbackModels(next);
                        }}
                        title="Set as primary (#1) model"
                      >
                        Set #1
                      </button>
                    </div>
                    {chosenModelObj?.description && (
                      <div className="text-xxs text-muted mt-2" style={{ lineHeight: 1.4 }}>
                        {chosenModelObj.description}
                      </div>
                    )}
                  </div>

                  <div className="settings-card">
                    <div className="settings-card-title">Fallback Model Priority</div>
                    <div className="text-xs text-secondary mb-3">
                      Models are tried in order. If the top model hits a rate limit or fails, the next model runs automatically.
                    </div>

                    <div className="flex flex-col gap-2 mb-3">
                      {geminiFallbackModels.map((modelName, index) => {
                        const m = geminiModels.find(gm => gm.name === modelName);
                        const displayName = m ? m.display_name : modelName;
                        const status = testStatuses[modelName];
                        return (
                          <div key={`${modelName}-${index}`} className="pipeline-step-row" style={{ borderLeft: '3px solid #a855f7' }}>
                            <div className="flex items-center gap-3 flex-grow min-w-0">
                              <span className="text-muted text-xs font-mono flex-shrink-0">{(index + 1).toString().padStart(2, '0')}.</span>
                              <div className="flex flex-col min-w-0">
                                <span className="text-sm font-medium truncate">{displayName}</span>
                                <span className="text-xxs text-muted font-mono truncate">{modelName}</span>
                              </div>
                              {status && (
                                <span
                                  className={`status-dot ${status.state} flex-shrink-0`}
                                  title={status.state === 'success' ? `Online (${status.latency}s)` : status.state === 'error' ? `Error: ${status.error}` : 'Testing...'}
                                />
                              )}
                            </div>
                            <div className="flex items-center gap-1 flex-shrink-0">
                              <button className="btn-xs" disabled={status?.state === 'testing'} onClick={() => testModelAvailability(modelName)}>
                                {status?.state === 'testing' ? '...' : 'Test'}
                              </button>
                              <button className="btn-xs" disabled={index === 0} onClick={() => {
                                const l = [...geminiFallbackModels];
                                [l[index - 1], l[index]] = [l[index], l[index - 1]];
                                handleUpdateFallbackModels(l);
                              }}>↑</button>
                              <button className="btn-xs" disabled={index === geminiFallbackModels.length - 1} onClick={() => {
                                const l = [...geminiFallbackModels];
                                [l[index + 1], l[index]] = [l[index], l[index + 1]];
                                handleUpdateFallbackModels(l);
                              }}>↓</button>
                              <button className="btn-xs danger" onClick={() => {
                                handleUpdateFallbackModels(geminiFallbackModels.filter((_, i) => i !== index));
                              }}>✕</button>
                            </div>
                          </div>
                        );
                      })}
                      {geminiFallbackModels.length === 0 && (
                        <div className="text-sm text-error p-2">⚠ No models configured — AI steps will fail.</div>
                      )}
                    </div>

                    {/* Add model manually */}
                    <div className="flex gap-2 pt-3 border-t border-[var(--border-light)]">
                      <input
                        type="text"
                        className="detail-input flex-1 text-xs font-mono"
                        placeholder="Custom model ID, e.g. models/gemini-3.8-flash"
                        value={customModelName}
                        onChange={(e) => setCustomModelName(e.target.value)}
                        onKeyDown={(e) => { if (e.key === 'Enter') handleAddCustomModel(customModelName); }}
                      />
                      <button
                        className="btn-primary"
                        style={{ whiteSpace: 'nowrap', padding: '0.4rem 0.9rem' }}
                        onClick={() => handleAddCustomModel(customModelName)}
                      >
                        + Add Custom
                      </button>
                    </div>
                    <div className="text-xxs text-muted mt-2">
                      Full model list: <a href="https://ai.google.dev/gemini-api/docs/models" target="_blank" rel="noreferrer" style={{ color: 'var(--accent-primary)' }}>ai.google.dev/gemini-api/docs/models</a>
                    </div>
                  </div>
                </div>
                );
              })()}

              {/* ── SUB-TAB 3: ORGANIZATION ── */}
              {settingsSubTab === 'organization' && (() => {
                const samplePattern = (organizePattern || '{artist}/{album} ({year})/{track_number:02d} - {title}')
                  .replace('{artist}', 'Daft Punk')
                  .replace('{album}', 'Discovery')
                  .replace('{year}', '2001')
                  .replace('{track_number:02d}', '01')
                  .replace('{track_number}', '01')
                  .replace('{title}', 'One More Time')
                  .split('/')
                  .map(seg => toCleanEnglishFilename(seg) || 'Unknown')
                  .join('\\');
                const previewBase = customOutDir ? `${customOutDir.replace(/[\\/]+$/, '')}\\` : '<current folder>\\';
                const tokens = ['{artist}', '{album}', '{year}', '{track_number:02d}', '{title}'];

                return (
                  <div className="settings-card">
                    <div className="settings-card-title">File Organization & Naming</div>
                    <div className="text-xs text-secondary mb-3">
                      Configure folder structure and file renaming when applying tags. Batch apply renames files automatically using your pattern when enabled, or <code>{'{artist} - {title}'}</code> otherwise.
                    </div>
                    <div className="flex flex-col gap-3">
                      <label className="flex items-center gap-2 cursor-pointer">
                        <input
                          type="checkbox"
                          checked={organizeEnabled}
                          onChange={(e) => {
                            setOrganizeEnabled(e.target.checked);
                            localStorage.setItem('organizeEnabled', e.target.checked);
                          }}
                        />
                        <span className="text-sm font-medium">Use full folder organization pattern on save</span>
                      </label>

                      <div>
                        <label className="text-xs text-secondary block mb-1">Organization Pattern</label>
                        <input
                          type="text"
                          className="detail-input w-full"
                          value={organizePattern}
                          onChange={(e) => {
                            setOrganizePattern(e.target.value);
                            localStorage.setItem('organizePattern', e.target.value);
                          }}
                          placeholder="{artist}/{album} ({year})/{track_number:02d} - {title}"
                        />
                        <div className="flex items-center gap-1 flex-wrap mt-2">
                          <span className="text-xxs text-muted mr-1">Insert token:</span>
                          {tokens.map(tok => (
                            <button
                              key={tok}
                              type="button"
                              className="token-chip"
                              onClick={() => {
                                const next = `${organizePattern}${tok}`;
                                setOrganizePattern(next);
                                localStorage.setItem('organizePattern', next);
                              }}
                            >
                              {tok}
                            </button>
                          ))}
                        </div>
                      </div>

                      <div>
                        <label className="text-xs text-secondary block mb-1">Default Output Base Directory (optional)</label>
                        <input
                          type="text"
                          className="detail-input w-full"
                          value={customOutDir}
                          onChange={(e) => setCustomOutDir(e.target.value)}
                          placeholder="Leave empty to keep files in their current folder"
                        />
                      </div>

                      <div className="test-result" style={{ marginTop: '0.25rem' }}>
                        <div className="text-xxs text-muted uppercase font-semibold mb-1">Live Path Preview</div>
                        <div className="text-xs font-mono" style={{ color: 'var(--accent-cyan)', wordBreak: 'break-all' }}>
                          {previewBase}{samplePattern}.mp3
                        </div>
                      </div>
                    </div>
                  </div>
                );
              })()}
            </div>
          )}

        </section>
      </main>

      {/* Hidden HTML5 Audio Element (always mounted for instant playback) */}
      <audio
        ref={audioRef}
        onTimeUpdate={() => {
          if (audioRef.current) {
            setAudioCurrentTime(audioRef.current.currentTime || 0);
          }
        }}
        onLoadedMetadata={() => {
          if (audioRef.current) {
            setAudioDuration(audioRef.current.duration || 0);
          }
        }}
        onPlay={() => setIsPlaying(true)}
        onPause={() => setIsPlaying(false)}
        onEnded={() => {
          setIsPlaying(false);
          const idx = playingFile ? files.findIndex(f => f.file_path === playingFile.file_path) : -1;
          if (idx !== -1 && idx + 1 < files.length) {
            playTrack(files[idx + 1]);
          }
        }}
        onError={() => {
          setIsPlaying(false);
          if (playingFile) {
            setAudioError('Unable to decode this audio file in browser');
          }
        }}
      />

      {/* Docked Bottom Mini-Player */}
      {playingFile && (
        <footer className="audio-player-bar">
          <div className="player-track-info">
            <Music size={18} className="text-success flex-shrink-0" />
            <div className="flex flex-col min-w-0">
              <span className="text-sm font-semibold truncate">
                {playingFile.tags?.title || playingFile.file_name}
              </span>
              <span className="text-xs text-secondary truncate">
                {audioError
                  ? <span className="text-error">{audioError}</span>
                  : (playingFile.tags?.artist || playingFile.format)}
              </span>
            </div>
          </div>

          <div className="player-controls-col">
            <div className="player-transport">
              <button
                className="player-ctrl-btn"
                onClick={() => playAdjacentTrack(-1)}
                disabled={files.findIndex(f => f.file_path === playingFile.file_path) <= 0}
                title="Previous track"
              >
                <SkipBack size={16} />
              </button>
              <button
                className="player-play-btn"
                onClick={togglePlayPause}
                title={isPlaying ? 'Pause' : 'Play'}
              >
                {isPlaying ? <Pause size={16} /> : <Play size={16} />}
              </button>
              <button
                className="player-ctrl-btn"
                onClick={() => playAdjacentTrack(1)}
                disabled={(() => {
                  const idx = files.findIndex(f => f.file_path === playingFile.file_path);
                  return idx === -1 || idx >= files.length - 1;
                })()}
                title="Next track"
              >
                <SkipForward size={16} />
              </button>
            </div>
            <div className="player-seek-row">
              <span className="player-time">{formatTime(audioCurrentTime)}</span>
              <input
                type="range"
                className="player-range"
                min={0}
                max={audioDuration || 0}
                step="0.1"
                value={Math.min(audioCurrentTime, audioDuration || 0)}
                onChange={handleSeek}
                disabled={!audioDuration}
              />
              <span className="player-time">{formatTime(audioDuration)}</span>
            </div>
          </div>

          <div className="player-volume">
            <button
              className="player-ctrl-btn"
              onClick={toggleMute}
              title={isMuted || audioVolume === 0 ? 'Unmute' : 'Mute'}
            >
              {isMuted || audioVolume === 0 ? <VolumeX size={16} /> : <Volume2 size={16} />}
            </button>
            <input
              type="range"
              className="player-range"
              style={{ maxWidth: '90px' }}
              min={0}
              max={1}
              step="0.02"
              value={isMuted ? 0 : audioVolume}
              onChange={handleVolumeChange}
              title="Volume"
            />
            <button
              className="player-ctrl-btn"
              onClick={stopAudioPlayer}
              title="Close player"
            >
              <X size={16} />
            </button>
          </div>
        </footer>
      )}

      {/* Direct Delete Confirmation Modal */}
      {deleteConfirmState.open && (
        <div className="overlay">
          <div className="confirm-modal glass-panel glass-panel-glow">
            <div className="flex items-center gap-2 text-error font-semibold" style={{ fontSize: '1.05rem' }}>
              <AlertTriangle size={20} />
              <span>{deleteConfirmState.title}</span>
            </div>
            <p className="text-sm text-secondary" style={{ lineHeight: 1.5 }}>
              {deleteConfirmState.message}
            </p>
            <div className="modal-actions" style={{ paddingTop: '0.85rem' }}>
              <button
                className="btn-secondary"
                disabled={isDeleting}
                onClick={() => setDeleteConfirmState({ open: false, files: [], title: '', message: '' })}
              >
                Cancel
              </button>
              <button
                className="btn-danger"
                disabled={isDeleting}
                onClick={() => executeDeleteFiles(deleteConfirmState.files)}
              >
                <Trash2 size={14} />
                {isDeleting ? 'Deleting...' : 'Delete Permanently'}
              </button>
            </div>
          </div>
        </div>
      )}

      {/* Duplicate Tracks Warning & Confirmation Modal */}
      {showDuplicateModal && (
        <div className="overlay">
          <div className="dup-modal glass-panel glass-panel-glow">
            <div className="flex items-center justify-between gap-2">
              <div className="flex items-center gap-2 font-semibold" style={{ color: '#fbbf24', fontSize: '1.08rem' }}>
                <AlertTriangle size={20} />
                <span>Duplicate Tracks Warning ({duplicateGroups.length} group(s))</span>
              </div>
              <button
                className="player-ctrl-btn"
                onClick={() => setShowDuplicateModal(false)}
                title="Close"
              >
                <X size={18} />
              </button>
            </div>

            <div className="text-xs text-secondary" style={{ lineHeight: 1.5, background: 'rgba(245, 158, 11, 0.08)', border: '1px solid rgba(245, 158, 11, 0.25)', borderRadius: '6px', padding: '0.65rem 0.8rem' }}>
              <strong>Warning:</strong> Checked copies below will be <strong>permanently deleted from disk</strong>. Review each group carefully before confirming — we will wait for your decision.
            </div>

            <div className="modal-list-scroll">
              {duplicateGroups.map(group => (
                <div key={group.id} className="dup-group-card">
                  <div className="dup-group-header">
                    <span className="font-semibold truncate">{group.label}</span>
                    <span className="provider-cat-badge" style={{ color: '#fbbf24' }}>{group.reason}</span>
                  </div>
                  <div>
                    {group.files.map(f => {
                      const markedRemove = selectedDuplicatesToRemove.includes(f.file_path);
                      return (
                        <label key={f.file_path} className="dup-file-row">
                          <div className="flex items-center gap-3 min-w-0 flex-1">
                            <input
                              type="checkbox"
                              checked={markedRemove}
                              onChange={() => {
                                setSelectedDuplicatesToRemove(prev =>
                                  prev.includes(f.file_path)
                                    ? prev.filter(p => p !== f.file_path)
                                    : [...prev, f.file_path]
                                );
                              }}
                            />
                            <div className="flex flex-col min-w-0">
                              <span className="text-sm font-medium truncate">
                                {f.file_name}
                                {f.recommended_keep && (
                                  <span className="text-xxs text-success ml-2">(Recommended Keep)</span>
                                )}
                              </span>
                              <span className="file-path-sub">{f.file_path}</span>
                            </div>
                          </div>
                          <div className="flex items-center gap-2 flex-shrink-0">
                            <span className="text-xs text-muted">{f.format} · {f.file_size_mb} MB</span>
                            <span className={markedRemove ? 'dup-remove-pill' : 'dup-keep-pill'}>
                              {markedRemove ? 'REMOVE' : 'KEEP'}
                            </span>
                          </div>
                        </label>
                      );
                    })}
                  </div>
                </div>
              ))}
            </div>

            <div className="modal-actions" style={{ paddingTop: '0.85rem' }}>
              <button
                className="btn-secondary"
                disabled={isDeleting}
                onClick={() => setShowDuplicateModal(false)}
              >
                Cancel (Keep All)
              </button>
              <button
                className="btn-danger"
                disabled={isDeleting || selectedDuplicatesToRemove.length === 0}
                onClick={async () => {
                  const targets = [...selectedDuplicatesToRemove];
                  setShowDuplicateModal(false);
                  await executeDeleteFiles(targets);
                }}
              >
                <Trash2 size={14} />
                {isDeleting ? 'Removing...' : `Remove Selected Duplicates (${selectedDuplicatesToRemove.length})`}
              </button>
            </div>
          </div>
        </div>
      )}

    </div>
  );
}
