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
  ArrowDown,
  Link2,
  Download,
  ExternalLink,
  Globe,
  Power,
  Palette,
  Headphones,
  ChevronUp,
  ChevronDown,
  KeyRound,
  Eye,
  EyeOff,
  LocateFixed,
  FolderInput,
  Shuffle,
  Repeat,
  ListMusic,
  Copy,
  Edit3
} from 'lucide-react';
import MusicPlayerView from './MusicPlayerView';

const API_BASE = import.meta.env.DEV ? 'http://localhost:8000/api' : '/api';

export default function App() {
  const [activeTab, setActiveTab] = useState('organizer');
  const [hasVisitedPlayer, setHasVisitedPlayer] = useState(false);
  const rightPanelRef = useRef(null);
  const leftListScrollRef = useRef(null);
  const tabScrollTopsRef = useRef({});

  const switchTab = (nextTab) => {
    if (nextTab === activeTab) return;
    if (rightPanelRef.current) {
      tabScrollTopsRef.current[activeTab] = rightPanelRef.current.scrollTop;
    }
    if (leftListScrollRef.current && (activeTab === 'organizer' || activeTab === 'transcoder' || activeTab === 'settings')) {
      tabScrollTopsRef.current._leftList = leftListScrollRef.current.scrollTop;
    }
    if (nextTab === 'player') {
      setHasVisitedPlayer(true);
    }
    setActiveTab(nextTab);
  };

  useEffect(() => {
    if (activeTab === 'player') {
      setHasVisitedPlayer(true);
    }
    requestAnimationFrame(() => {
      if (rightPanelRef.current && tabScrollTopsRef.current[activeTab] !== undefined) {
        rightPanelRef.current.scrollTop = tabScrollTopsRef.current[activeTab];
      }
      if (
        leftListScrollRef.current &&
        (activeTab === 'organizer' || activeTab === 'transcoder' || activeTab === 'settings') &&
        tabScrollTopsRef.current._leftList !== undefined
      ) {
        leftListScrollRef.current.scrollTop = tabScrollTopsRef.current._leftList;
      }
    });
  }, [activeTab]);
  const [appTheme, setAppTheme] = useState(() => {
    try {
      return localStorage.getItem('aion_theme') || 'midnight-blue';
    } catch {
      return 'midnight-blue';
    }
  });

  useEffect(() => {
    document.documentElement.setAttribute('data-theme', appTheme);
    try {
      localStorage.setItem('aion_theme', appTheme);
    } catch {
      // ignore storage errors
    }
  }, [appTheme]);

  const APP_THEMES = [
    {
      id: 'midnight-blue',
      name: 'Midnight Blue',
      desc: 'Deep sapphire night with layered blue gradients and azure accents.',
      swatchClass: 'swatch-midnight-blue',
    },
    {
      id: 'ocean-cobalt',
      name: 'Ocean Cobalt',
      desc: 'Cool navy-to-cobalt twilight gradient with crisp sky highlights.',
      swatchClass: 'swatch-ocean-cobalt',
    },
    {
      id: 'ribbon-amber',
      name: 'Ribbon Amber',
      desc: 'Blue-black night with warm lit-window amber accents.',
      swatchClass: 'swatch-ribbon-amber',
    },
    {
      id: 'emerald-night',
      name: 'Emerald Night',
      desc: 'Deep slate-forest gradient with soft emerald accents.',
      swatchClass: 'swatch-emerald-night',
    },
  ];
  const [scanPath, setScanPath] = useState('');
  const [files, setFiles] = useState([]);
  const [selectedFile, setSelectedFile] = useState(null);
  const [isScanning, setIsScanning] = useState(false);
  const [isBrowsingFolder, setIsBrowsingFolder] = useState(false);
  const [isIdentifying, setIsIdentifying] = useState(false);
  const [identifyingPaths, setIdentifyingPaths] = useState({});
  const [isSaving, setIsSaving] = useState(false);
  
  // Tag editor forms
  const [editedMeta, setEditedMeta] = useState(null);
  const [manualSearchQuery, setManualSearchQuery] = useState('');
  const [lyricsTab, setLyricsTab] = useState('plain');
  const [lyricsSearchQuery, setLyricsSearchQuery] = useState('');
  const [lyricsCandidates, setLyricsCandidates] = useState([]);
  const [isSearchingLyrics, setIsSearchingLyrics] = useState(false);
  const [isExportingLrc, setIsExportingLrc] = useState(false);
  const [syncStudioLines, setSyncStudioLines] = useState([]);
  const [syncStudioTimestamps, setSyncStudioTimestamps] = useState({});
  const [syncStudioIndex, setSyncStudioIndex] = useState(0);
  const [statusMessage, setStatusMessage] = useState({ type: '', text: '' });

  // Reset lyrics search & sync studio when switching selected track
  useEffect(() => {
    setLyricsCandidates([]);
    setLyricsSearchQuery('');
    setSyncStudioLines([]);
    setSyncStudioTimestamps({});
    setSyncStudioIndex(0);
  }, [selectedFile?.file_path]);

  // In-App Audio Player State
  const audioRef = useRef(null);
  const isSeekingRef = useRef(false);
  const [playingFile, setPlayingFile] = useState(null);
  const [isPlaying, setIsPlaying] = useState(false);
  const [audioCurrentTime, setAudioCurrentTime] = useState(0);
  const [seekPreviewTime, setSeekPreviewTime] = useState(null);
  const [audioDuration, setAudioDuration] = useState(0);
  const [audioVolume, setAudioVolume] = useState(0.85);
  const [isMuted, setIsMuted] = useState(false);
  const [audioError, setAudioError] = useState('');
  const [playerQueue, setPlayerQueue] = useState([]);
  const [playerShuffle, setPlayerShuffle] = useState(false);
  const [playerRepeat, setPlayerRepeat] = useState('off'); // 'off' | 'all' | 'one'
  const [showNowPlayingSheet, setShowNowPlayingSheet] = useState(false);
  const [miniCoverError, setMiniCoverError] = useState(false);
  const [playingCoverTick, setPlayingCoverTick] = useState(0);
  const [jumpToPlayingSignal, setJumpToPlayingSignal] = useState(0);
  const [detailCoverError, setDetailCoverError] = useState(false);
  const [detailCoverTick, setDetailCoverTick] = useState(0);
  const [isFindingSheetLyrics, setIsFindingSheetLyrics] = useState(false);
  const [isFixingSheetMeta, setIsFixingSheetMeta] = useState(false);
  const [npRightTab, setNpRightTab] = useState('lyrics'); // 'lyrics' | 'queue' | 'details'
  const [npLyricsFontSize, setNpLyricsFontSize] = useState(1.04);
  const [isEditingSheetTags, setIsEditingSheetTags] = useState(false);
  const [sheetEditDraft, setSheetEditDraft] = useState(null);
  const [isSavingSheetTags, setIsSavingSheetTags] = useState(false);
  const sheetActiveLyricRef = useRef(null);

  useEffect(() => {
    setIsEditingSheetTags(false);
    setSheetEditDraft(null);
  }, [playingFile?.file_path]);

  const openInlineSheetTagEditor = () => {
    if (!playingFile || playingFile.is_remote_stream) return;
    const t = playingFile.tags || {};
    setSheetEditDraft({
      title: t.title || '',
      artist: t.artist || '',
      album: t.album || '',
      album_artist: t.album_artist || '',
      year: t.year || '',
      genre: t.genre || '',
      track_number: t.track_number || '',
      disc_number: t.disc_number || '',
      bpm: t.bpm || '',
      key: t.key || '',
      lyrics: t.lyrics || '',
      synced_lyrics: t.synced_lyrics || '',
    });
    setNpRightTab('details');
    setIsEditingSheetTags(true);
  };

  const handleSaveSheetTags = async () => {
    if (!playingFile || !sheetEditDraft || isSavingSheetTags) return;
    setIsSavingSheetTags(true);
    try {
      const merged = { ...(playingFile.tags || {}), ...sheetEditDraft };
      const res = await fetch(`${API_BASE}/write-tags`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          file_path: playingFile.file_path,
          metadata: merged,
          cover_url: null,
          organize: false,
        }),
      });
      const data = await res.json().catch(() => ({}));
      if (res.ok && data.success) {
        syncPlayingFileMetadata(playingFile.file_path, merged);
        setIsEditingSheetTags(false);
        showStatus('Saved updated tags to audio file!', 'success');
      } else {
        showStatus(data.detail || 'Could not save tags (file may be locked)', 'error');
      }
    } catch {
      showStatus('Network error while saving tags', 'error');
    } finally {
      setIsSavingSheetTags(false);
    }
  };

  // Sync default audio player volume with the user's current laptop system volume on startup
  useEffect(() => {
    fetch(`${API_BASE}/system/volume`)
      .then((r) => r.json())
      .then((data) => {
        if (data && data.success && typeof data.volume === 'number' && !Number.isNaN(data.volume)) {
          const clamped = Math.max(0, Math.min(1, data.volume));
          setAudioVolume(clamped);
          if (audioRef.current) {
            audioRef.current.volume = clamped;
          }
        }
      })
      .catch(() => {});
  }, []);

  useEffect(() => {
    setDetailCoverError(false);
  }, [selectedFile?.file_path, detailCoverTick]);

  useEffect(() => {
    setMiniCoverError(false);
  }, [playingFile?.file_path, playingCoverTick]);

  useEffect(() => {
    if (!playingFile) {
      setShowNowPlayingSheet(false);
    }
  }, [playingFile]);

  useEffect(() => {
    if (!showNowPlayingSheet) return;
    const onKey = (e) => {
      if (e.key === 'Escape') setShowNowPlayingSheet(false);
    };
    window.addEventListener('keydown', onKey);
    return () => window.removeEventListener('keydown', onKey);
  }, [showNowPlayingSheet]);

  const getPlayingCoverUrl = (file) => {
    if (!file) return null;
    if (file.cover_url) return file.cover_url;
    if (!file.is_remote_stream && file.file_path) {
      return `${API_BASE}/cover?path=${encodeURIComponent(file.file_path)}${playingCoverTick ? `&v=${playingCoverTick}` : ''}`;
    }
    return null;
  };

  // Keep playingFile, playerQueue, and Organizer files in sync whenever a song's metadata/cover/lyrics update
  const syncPlayingFileMetadata = (filePath, updatedTags = {}, newPath = null) => {
    if (!filePath) return;
    const mergedPatch = (prevTags = {}) => {
      const next = { ...prevTags };
      Object.entries(updatedTags || {}).forEach(([k, v]) => {
        if (v !== undefined && v !== null) {
          next[k] = v;
        }
      });
      return next;
    };
    const nextFilePath = newPath || filePath;
    const nextFileName = newPath ? newPath.split(/[/\\]/).pop() : null;

    setPlayingFile((prev) => {
      if (!prev || prev.file_path !== filePath) return prev;
      return {
        ...prev,
        file_path: nextFilePath,
        file_name: nextFileName || prev.file_name,
        tags: mergedPatch(prev.tags),
      };
    });
    setPlayerQueue((prev) =>
      prev.map((item) =>
        item.file_path === filePath
          ? {
              ...item,
              file_path: nextFilePath,
              file_name: nextFileName || item.file_name,
              tags: mergedPatch(item.tags),
            }
          : item
      )
    );
    setFiles((prev) =>
      prev.map((f) =>
        f.file_path === filePath
          ? {
              ...f,
              file_path: nextFilePath,
              file_name: nextFileName || f.file_name,
              tags: mergedPatch(f.tags),
            }
          : f
      )
    );
    setPlayingCoverTick((t) => t + 1);
    setDetailCoverTick((t) => t + 1);
  };

  const handleJumpToPlayingSong = (e) => {
    if (e && e.stopPropagation) e.stopPropagation();
    if (!playingFile) return;
    setShowNowPlayingSheet(false);
    setActiveTab('player');
    setJumpToPlayingSignal((s) => s + 1);
  };

  const handleFixSheetMetadata = async () => {
    if (!playingFile || playingFile.is_remote_stream || isFixingSheetMeta) return;
    const fp = playingFile.file_path;
    setIsFixingSheetMeta(true);
    showStatus(`Fixing metadata for "${playingFile.tags?.title || playingFile.file_name}"...`, 'info', 0);
    try {
      const idRes = await fetch(`${API_BASE}/identify`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          file_path: fp,
          pipeline: pipelineOrder.filter(s => s.enabled).map(s => s.id),
          use_gemini_final: useGeminiFinal,
          resolver_mode: resolverMode,
          fallback_to_pipeline: true,
          fix_metadata: true,
          fix_cover: true,
          fix_lyrics: true,
        }),
      });
      const idData = await idRes.json().catch(() => ({}));
      if (!idRes.ok || !idData.success || !idData.metadata) {
        showStatus(idData.detail || 'Could not find a confident match for this song', 'warning');
        return;
      }
      const merged = { ...(playingFile.tags || {}), ...idData.metadata };
      const saveRes = await fetch(`${API_BASE}/write-tags`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          file_path: fp,
          metadata: merged,
          cover_url: idData.metadata.cover_url || null,
          organize: false,
        }),
      });
      const saveData = await saveRes.json().catch(() => ({}));
      if (saveRes.ok && saveData.success) {
        syncPlayingFileMetadata(fp, {
          ...merged,
          has_cover: idData.metadata.cover_url ? true : playingFile.tags?.has_cover,
        });
        showStatus('Updated metadata, cover art & lyrics!', 'success');
      } else {
        showStatus(saveData.detail || 'Could not save metadata right now', 'warning');
      }
    } catch {
      showStatus('Failed to connect to metadata resolver', 'error');
    } finally {
      setIsFixingSheetMeta(false);
    }
  };

  const handleShiftSheetLyrics = async (offsetMs) => {
    if (!playingFile || playingFile.is_remote_stream) return;
    const current = playingFile.tags?.synced_lyrics || '';
    if (!current.trim()) return;
    const tagRe = /\[(\d{1,2}):(\d{2})(?:[.:](\d{1,3}))?\]/g;
    const shifted = current.split('\n').map(line =>
      line.replace(tagRe, (_m, mStr, sStr, fStr) => {
        const ms = fStr ? parseInt(fStr.padEnd(3, '0').slice(0, 3), 10) : 0;
        const nextMs = Math.max(0, (parseInt(mStr, 10) * 60 + parseInt(sStr, 10)) * 1000 + ms + offsetMs);
        return formatLrcTimestamp(nextMs / 1000);
      })
    ).join('\n');

    syncPlayingFileMetadata(playingFile.file_path, { synced_lyrics: shifted });
    try {
      await fetch(`${API_BASE}/write-tags`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          file_path: playingFile.file_path,
          metadata: { ...(playingFile.tags || {}), synced_lyrics: shifted },
          cover_url: null,
          organize: false,
        }),
      });
      showStatus(`Shifted synced lyrics by ${offsetMs > 0 ? '+' : ''}${(offsetMs / 1000).toFixed(1)}s`, 'info', 2000);
    } catch {}
  };

  const handleRevealPlayingFile = async () => {
    if (!playingFile?.file_path || playingFile.is_remote_stream) return;
    try {
      const res = await fetch(`${API_BASE}/reveal-file`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ file_path: playingFile.file_path }),
      });
      if (!res.ok) showStatus('Could not open file location', 'error');
    } catch {
      showStatus('Could not open file location', 'error');
    }
  };

  const handleEditPlayingInOrganizer = () => {
    if (!playingFile || playingFile.is_remote_stream) return;
    const fp = playingFile.file_path;
    const dir = fp.replace(/[\\/][^\\/]+$/, '');
    setShowNowPlayingSheet(false);
    setActiveTab('organizer');
    const existing = files.find((f) => f.file_path === fp);
    if (existing) {
      handleSelectFile(existing);
    } else if (dir) {
      setScanPath(dir);
      performScan(dir).then(() => {
        handleSelectFile(playingFile);
      });
    }
  };

  const handleCopySheetLyrics = () => {
    const text = (playingFile?.tags?.lyrics || playingFile?.tags?.synced_lyrics || '').trim();
    if (!text) return;
    navigator.clipboard?.writeText(text).then(
      () => showStatus('Lyrics copied to clipboard', 'success', 2000),
      () => showStatus('Could not copy lyrics', 'error')
    );
  };

  const handleFindSheetLyrics = async () => {
    if (!playingFile || playingFile.is_remote_stream) return;
    setIsFindingSheetLyrics(true);
    try {
      const res = await fetch(`${API_BASE}/lyrics/search`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          file_path: playingFile.file_path,
          title: playingFile.tags?.title || '',
          artist: playingFile.tags?.artist || '',
          album: playingFile.tags?.album || '',
          duration: playingFile.duration || audioDuration || null,
          limit: 5,
        }),
      });
      const data = await res.json().catch(() => ({}));
      if (res.ok && data.success && data.candidates?.length > 0) {
        const best = data.candidates[0];
        const nextLyrics = best.plain_lyrics || playingFile.tags?.lyrics || '';
        const nextSynced = best.synced_lyrics || playingFile.tags?.synced_lyrics || '';
        setPlayingFile((prev) =>
          prev && prev.file_path === playingFile.file_path
            ? { ...prev, tags: { ...(prev.tags || {}), lyrics: nextLyrics, synced_lyrics: nextSynced } }
            : prev
        );
        // Permanently embed into the audio file
        const merged = { ...(playingFile.tags || {}), lyrics: nextLyrics, synced_lyrics: nextSynced };
        const saveRes = await fetch(`${API_BASE}/write-tags`, {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({
            file_path: playingFile.file_path,
            metadata: merged,
            cover_url: null,
            organize: false,
          }),
        });
        const saveData = await saveRes.json().catch(() => ({}));
        if (saveRes.ok && saveData.success) {
          showStatus(`Found & embedded ${best.has_synced ? 'synced LRC' : 'plain'} lyrics (${best.source})!`, 'success');
        } else {
          showStatus(`Loaded lyrics from ${best.source}`, 'info');
        }
      } else {
        showStatus('No lyrics found for this song.', 'warning');
      }
    } catch {
      showStatus('Failed to search lyrics', 'error');
    } finally {
      setIsFindingSheetLyrics(false);
    }
  };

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

    const trackKey = file.file_path || file.stream_url;
    const currentKey = playingFile?.file_path || playingFile?.stream_url;
    if (trackKey && currentKey === trackKey) {
      await togglePlayPause();
      return;
    }

    setPlayingFile(file);
    setAudioCurrentTime(0);
    setAudioDuration(0);
    setAudioError('');
    audio.src = file.stream_url
      ? file.stream_url
      : `${API_BASE}/audio?path=${encodeURIComponent(file.file_path)}`;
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

  const playDownloaderTrack = (track) => {
    if (!track?.best_url) return;
    const streamUrl = `${API_BASE}/downloader/preview?url=${encodeURIComponent(track.best_url)}&referer=${encodeURIComponent(track.page_url || 'https://melonmusic.ir/')}`;
    playTrack({
      id: track.id,
      file_path: `stream:${track.id}`,
      stream_url: streamUrl,
      file_name: `${track.artist} - ${track.title}.mp3`,
      format: `${track.best_quality || '320'} kbps`,
      cover_url: track.cover_url || '',
      tags: { title: track.title, artist: track.artist },
      is_remote_stream: true,
    });
  };

  const searchArtistOnline = (artistName) => {
    const clean = (artistName || '').trim();
    if (!clean || clean === 'Unknown Artist') return;
    setDownloaderSearchMode('artist');
    setDownloaderQuery(clean);
    setActiveTab('downloader');
    handleScraperSearch(null, clean, 'artist');
  };

  const playFromPlayerQueue = (track, queue) => {
    if (Array.isArray(queue) && queue.length > 0) {
      setPlayerQueue(queue);
    }
    playTrack(track);
  };

  const playAdjacentTrack = (delta, fromAutoEnd = false) => {
    if (!playingFile) return;
    if (fromAutoEnd && playerRepeat === 'one') {
      const audio = audioRef.current;
      if (audio) {
        audio.currentTime = 0;
        audio.play().catch(() => {});
      }
      return;
    }
    if (playingFile.is_remote_stream && downloaderResults.length > 0) {
      const idx = downloaderResults.findIndex(t => t.id === playingFile.id);
      if (idx === -1) return;
      const nextIdx = idx + delta;
      if (nextIdx >= 0 && nextIdx < downloaderResults.length) {
        playDownloaderTrack(downloaderResults[nextIdx]);
      }
      return;
    }
    // Prefer Music Player queue if current track belongs to it
    const activeList = playerQueue.some(f => f.file_path === playingFile.file_path)
      ? playerQueue
      : files;
    if (activeList.length === 0) return;
    const idx = activeList.findIndex(f => f.file_path === playingFile.file_path);
    if (idx === -1) return;

    if (playerShuffle && activeList.length > 1) {
      let randIdx = idx;
      while (randIdx === idx) {
        randIdx = Math.floor(Math.random() * activeList.length);
      }
      playTrack(activeList[randIdx]);
      return;
    }

    let nextIdx = idx + delta;
    if (nextIdx >= activeList.length) {
      if (playerRepeat === 'all') nextIdx = 0;
      else return;
    } else if (nextIdx < 0) {
      if (playerRepeat === 'all') nextIdx = activeList.length - 1;
      else return;
    }
    playTrack(activeList[nextIdx]);
  };

  const commitSeek = (nextTime) => {
    const audio = audioRef.current;
    if (audio && Number.isFinite(nextTime)) {
      const clamped = Math.max(0, Math.min(nextTime, Number.isFinite(audio.duration) ? audio.duration : nextTime));
      audio.currentTime = clamped;
      setAudioCurrentTime(clamped);
    }
    setSeekPreviewTime(null);
  };

  const handleSeekChange = (e) => {
    const nextTime = parseFloat(e.target.value);
    if (!Number.isFinite(nextTime)) return;
    setSeekPreviewTime(nextTime);
    if (!isSeekingRef.current) {
      commitSeek(nextTime);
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

  // Official-Website Metadata Resolver mode ('official' default, or 'pipeline' fallback)
  const [resolverMode, setResolverMode] = useState(() => {
    try {
      return localStorage.getItem('aion_resolver_mode') || 'official';
    } catch {
      return 'official';
    }
  });
  const handleResolverModeChange = (mode) => {
    setResolverMode(mode);
    try {
      localStorage.setItem('aion_resolver_mode', mode);
    } catch {}
  };

  // Selective Check & Fix options (Metadata, Cover Photo, Lyrics, or All)
  const [fixOptions, setFixOptions] = useState(() => {
    try {
      const saved = JSON.parse(localStorage.getItem('aion_fix_options') || '{}');
      return {
        metadata: saved.metadata !== undefined ? Boolean(saved.metadata) : true,
        cover: saved.cover !== undefined ? Boolean(saved.cover) : true,
        lyrics: saved.lyrics !== undefined ? Boolean(saved.lyrics) : true,
      };
    } catch {
      return { metadata: true, cover: true, lyrics: true };
    }
  });
  const allFixSelected = fixOptions.metadata && fixOptions.cover && fixOptions.lyrics;
  const anyFixSelected = fixOptions.metadata || fixOptions.cover || fixOptions.lyrics;
  const isLyricsOnlyFix = !fixOptions.metadata && !fixOptions.cover && fixOptions.lyrics;

  // Organizer list sorting
  const [orgSortBy, setOrgSortBy] = useState('file_name'); // 'file_name' | 'title' | 'artist' | 'size' | 'lyrics'
  const [orgSortDir, setOrgSortDir] = useState('asc'); // 'asc' | 'desc'

  const sortedOrganizerFiles = React.useMemo(() => {
    const arr = [...files];
    const dir = orgSortDir === 'desc' ? -1 : 1;
    const cmp = (a, b) => String(a || '').localeCompare(String(b || ''), undefined, { sensitivity: 'base' }) * dir;
    if (orgSortBy === 'title') {
      arr.sort((a, b) => cmp(a.tags?.title || a.file_name, b.tags?.title || b.file_name));
    } else if (orgSortBy === 'artist') {
      arr.sort((a, b) => cmp(a.tags?.artist || '', b.tags?.artist || '') || cmp(a.file_name, b.file_name));
    } else if (orgSortBy === 'size') {
      arr.sort((a, b) => ((Number(a.file_size_mb) || 0) - (Number(b.file_size_mb) || 0)) * dir);
    } else if (orgSortBy === 'lyrics') {
      const rank = (f) => (f.tags?.synced_lyrics ? 2 : f.tags?.lyrics ? 1 : 0);
      arr.sort((a, b) => ((rank(a) - rank(b)) * dir) || cmp(a.file_name, b.file_name));
    } else {
      arr.sort((a, b) => cmp(a.file_name, b.file_name));
    }
    return arr;
  }, [files, orgSortBy, orgSortDir]);

  const toggleFixOption = (key) => {
    setFixOptions(prev => {
      const next = key === 'all'
        ? (() => {
            const target = !(prev.metadata && prev.cover && prev.lyrics);
            return { metadata: target, cover: target, lyrics: target };
          })()
        : { ...prev, [key]: !prev[key] };
      try {
        localStorage.setItem('aion_fix_options', JSON.stringify(next));
      } catch {}

      // When ONLY Lyrics is selected, automatically uncheck tracks that already have synced LRC lyrics
      if (!next.metadata && !next.cover && next.lyrics) {
        const syncedSet = new Set(
          files.filter(f => Boolean(f.tags?.synced_lyrics)).map(f => f.file_path)
        );
        setSelectedOrganizerFiles(curr => {
          const filtered = curr.filter(p => !syncedSet.has(p));
          const removed = curr.length - filtered.length;
          if (removed > 0) {
            showStatus(`Unchecked ${removed} track(s) that already have synced LRC lyrics`, 'info', 3500);
          }
          return filtered;
        });
      }

      return next;
    });
  };

  // Diff Modal
  const [showDiffModal, setShowDiffModal] = useState(false);
  const [originalMeta, setOriginalMeta] = useState(null);
  const [proposedMeta, setProposedMeta] = useState(null);
  const [diffSelections, setDiffSelections] = useState({});

  const buildDiffSelections = (orig, prop) => {
    const selections = {};
    const fields = ['title', 'artist', 'album', 'album_artist', 'year', 'genre', 'track_number', 'disc_number', 'bpm', 'key'];
    fields.forEach(key => {
      const oldVal = orig?.[key] !== undefined && orig?.[key] !== null ? String(orig[key]) : '';
      const newVal = prop?.[key] !== undefined && prop?.[key] !== null ? String(prop[key]) : '';
      selections[key] = fixOptions.metadata && oldVal !== newVal && newVal !== '';
    });
    selections.cover_url = fixOptions.cover && Boolean(prop?.cover_url);
    selections.lyrics = fixOptions.lyrics && Boolean(prop?.lyrics || prop?.synced_lyrics);
    selections.rename_file = fixOptions.metadata;
    return selections;
  };

  const openDiffPanel = (file, orig, prop) => {
    setSelectedFile(file);
    setOriginalMeta(orig);
    setProposedMeta(prop);
    setDiffSelections(buildDiffSelections(orig, prop));
    setShowDiffModal(true);
  };

  // Transcoder State
  const [selectedTranscodeFiles, setSelectedTranscodeFiles] = useState([]);
  const [nonMp3Only, setNonMp3Only] = useState(false);
  const [targetFormat, setTargetFormat] = useState('mp3');
  const [deleteSource, setDeleteSource] = useState(false);
  const [transcodeProgress, setTranscodeProgress] = useState({});

  // Music Downloader (Web Scraper) State
  const [scraperProviders, setScraperProviders] = useState([]);
  const [useSmartSearch, setUseSmartSearch] = useState(true);
  const [smartSearchInfo, setSmartSearchInfo] = useState(null);
  const [downloaderSearchMode, setDownloaderSearchMode] = useState('artist');
  const [downloaderQuery, setDownloaderQuery] = useState('');
  const [downloaderResults, setDownloaderResults] = useState([]);
  const [downloaderTotal, setDownloaderTotal] = useState(null);
  const [isSearchingScraper, setIsSearchingScraper] = useState(false);
  const [downloaderError, setDownloaderError] = useState('');
  const [downloadOutputDir, setDownloadOutputDir] = useState('');
  const [checkLibraryExists, setCheckLibraryExists] = useState(true);
  const [libraryCheckDir, setLibraryCheckDir] = useState('');
  const [hideAlreadyExisting, setHideAlreadyExisting] = useState(false);
  const [downloaderExistingCount, setDownloaderExistingCount] = useState(0);
  const [downloaderNewCount, setDownloaderNewCount] = useState(0);
  const [resolvedArtistInfo, setResolvedArtistInfo] = useState(null);
  const [includeRemixes, setIncludeRemixes] = useState(true);
  const [cleanDownloadedTags, setCleanDownloadedTags] = useState(true);
  const [downloadStates, setDownloadStates] = useState({});

  useEffect(() => {
    const loadScraperProviders = async () => {
      try {
        const res = await fetch(`${API_BASE}/downloader/providers`);
        const data = await res.json();
        if (res.ok && data.success) {
          if (Array.isArray(data.providers)) {
            setScraperProviders(data.providers);
          }
          if (data.default_output_dir) {
            setDownloadOutputDir(prev => prev || data.default_output_dir);
          }
          if (data.default_library_dir) {
            setLibraryCheckDir(prev => prev || data.default_library_dir);
          }
        }
      } catch (err) {
        console.error('Failed to load downloader defaults:', err);
      }
    };
    loadScraperProviders();
  }, []);

  const handleScraperSearch = async (e, overrideQuery = null, overrideMode = null) => {
    if (e && e.preventDefault) e.preventDefault();
    const q = (overrideQuery !== null ? overrideQuery : downloaderQuery).trim();
    const mode = overrideMode || downloaderSearchMode;
    if (!q) {
      showStatus('Enter an artist or song name to search', 'warning');
      return;
    }
    setIsSearchingScraper(true);
    setDownloaderError('');
    try {
      const res = await fetch(`${API_BASE}/downloader/search`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          query: q,
          provider: 'all',
          search_mode: mode,
          limit: 50,
          include_remixes: includeRemixes,
          output_dir: downloadOutputDir || scanPath || undefined,
          check_library: checkLibraryExists,
          library_dir: checkLibraryExists ? (libraryCheckDir || scanPath || undefined) : undefined,
          use_smart_search: useSmartSearch,
        }),
      });
      const data = await res.json().catch(() => ({}));
      if (res.ok && data.success) {
        const list = data.results || [];
        setDownloaderResults(list);
        setDownloaderTotal(list.length);
        setDownloaderExistingCount(data.existing_count || 0);
        setDownloaderNewCount(data.new_count ?? list.filter(x => !x.already_exists).length);
        setResolvedArtistInfo(data.resolved_artist || null);
        setSmartSearchInfo(data.smart_search || null);
        if (list.length === 0) {
          showStatus(`No songs found for "${q}"`, 'info');
        } else {
          showStatus(`Found ${data.new_count ?? list.length} new song(s)`, 'success');
        }
      } else {
        const msg = data.detail || 'Search failed';
        setDownloaderError(msg);
        showStatus(msg, 'error');
      }
    } catch (err) {
      console.error('Downloader search failed:', err);
      setDownloaderError('Could not connect to backend scraper API');
      showStatus('Could not connect to backend scraper API', 'error');
    } finally {
      setIsSearchingScraper(false);
    }
  };

  const handleDownloadScrapedTrack = async (track) => {
    const chosenUrl = track.best_url;
    if (!chosenUrl) return;
    const targetDir = (downloadOutputDir || scanPath || '').trim();
    setDownloadStates(prev => ({ ...prev, [track.id]: { status: 'downloading' } }));
    try {
      const res = await fetch(`${API_BASE}/downloader/download`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          url: chosenUrl,
          artist: track.artist,
          title: track.title,
          output_dir: targetDir || undefined,
          cover_url: track.cover_url || undefined,
          clean_tags: cleanDownloadedTags,
          referer: track.page_url || 'https://melonmusic.ir/',
        }),
      });
      const data = await res.json().catch(() => ({}));
      if (res.ok && data.success) {
        setDownloadStates(prev => ({
          ...prev,
          [track.id]: {
            status: 'done',
            fileName: data.file_name,
            bitrate: data.bitrate_kbps,
            sizeMb: (data.size_bytes / (1024 * 1024)).toFixed(2),
          },
        }));
        setDownloaderResults(prev =>
          prev.map(item =>
            item.id === track.id
              ? { ...item, already_exists: true, already_downloaded: true, existing_path: data.file_path, existing_source: 'download_folder' }
              : item
          )
        );
        showStatus(`Downloaded: ${data.file_name} (${data.bitrate_kbps} kbps)`, 'success');
        if (scanPath && targetDir && scanPath.trim().toLowerCase() === targetDir.toLowerCase()) {
          performScan(scanPath);
        }
      } else {
        const msg = data.detail || 'Download failed';
        setDownloadStates(prev => ({ ...prev, [track.id]: { status: 'error', error: msg } }));
        showStatus(msg, 'error');
      }
    } catch (err) {
      console.error('Download failed:', err);
      setDownloadStates(prev => ({ ...prev, [track.id]: { status: 'error', error: 'Network error' } }));
      showStatus('Download failed due to network error', 'error');
    }
  };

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
      name: 'Free Tier',
      badge: 'No API Required',
      desc: 'Zero setup. Uses only open, keyless APIs.',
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
      name: 'Personal API',
      badge: 'Recommended',
      desc: 'Free API keys with Gemini AI conflict resolution.',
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
      name: 'Full Stack',
      badge: 'Best Results',
      desc: 'All providers enabled, including BPM, key, and Spotify artwork.',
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
  const [apiKeysList, setApiKeysList] = useState([]);
  const [apiKeyDrafts, setApiKeyDrafts] = useState({});
  const [revealedApiKeys, setRevealedApiKeys] = useState({});
  const [isSavingApiKeys, setIsSavingApiKeys] = useState(false);
  const [apiKeysEnvPath, setApiKeysEnvPath] = useState('');
  const [defaultOrganizerDraft, setDefaultOrganizerDraft] = useState('');
  const [defaultPlayerDraft, setDefaultPlayerDraft] = useState('');
  const [defaultPlayerDir, setDefaultPlayerDir] = useState('');
  const [defaultDownloadDraft, setDefaultDownloadDraft] = useState('');
  const [defaultLibraryDraft, setDefaultLibraryDraft] = useState('');
  const [isSavingDefaults, setIsSavingDefaults] = useState(false);
  const [userDataDir, setUserDataDir] = useState('');
  const prefsLoadedRef = useRef(false);

  // Hydrate persistent UI preferences from Drive C (%APPDATA%\AionTrackOrganizer\preferences.json)
  useEffect(() => {
    fetch(`${API_BASE}/user-data/preferences`)
      .then((r) => r.json())
      .then((data) => {
        if (data && data.success) {
          if (data.data_dir) setUserDataDir(data.data_dir);
          const p = data.preferences || {};
          if (p.appTheme) setAppTheme(p.appTheme);
          if (p.fixOptions && typeof p.fixOptions === 'object') {
            setFixOptions((prev) => ({ ...prev, ...p.fixOptions }));
          }
          if (typeof p.organizeEnabled === 'boolean') setOrganizeEnabled(p.organizeEnabled);
          if (typeof p.organizePattern === 'string' && p.organizePattern) setOrganizePattern(p.organizePattern);
          if (typeof p.customOutDir === 'string') setCustomOutDir(p.customOutDir);
          if (typeof p.resolverMode === 'string' && p.resolverMode) setResolverMode(p.resolverMode);
          if (typeof p.useGeminiFinal === 'boolean') setUseGeminiFinal(p.useGeminiFinal);
          if (typeof p.useSmartSearch === 'boolean') setUseSmartSearch(p.useSmartSearch);
          if (typeof p.includeRemixes === 'boolean') setIncludeRemixes(p.includeRemixes);
          if (typeof p.cleanDownloadedTags === 'boolean') setCleanDownloadedTags(p.cleanDownloadedTags);
          if (typeof p.checkLibraryExists === 'boolean') setCheckLibraryExists(p.checkLibraryExists);
          if (typeof p.hideAlreadyExisting === 'boolean') setHideAlreadyExisting(p.hideAlreadyExisting);
        }
      })
      .catch(() => {})
      .finally(() => {
        prefsLoadedRef.current = true;
      });
  }, []);

  // Auto-save UI preferences to Drive C whenever they change
  useEffect(() => {
    if (!prefsLoadedRef.current) return;
    const timer = setTimeout(() => {
      fetch(`${API_BASE}/user-data/preferences`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          preferences: {
            appTheme,
            fixOptions,
            organizeEnabled,
            organizePattern,
            customOutDir,
            resolverMode,
            useGeminiFinal,
            useSmartSearch,
            includeRemixes,
            cleanDownloadedTags,
            checkLibraryExists,
            hideAlreadyExisting,
          },
        }),
      }).catch(() => {});
    }, 450);
    return () => clearTimeout(timer);
  }, [
    appTheme,
    fixOptions,
    organizeEnabled,
    organizePattern,
    customOutDir,
    resolverMode,
    useGeminiFinal,
    useSmartSearch,
    includeRemixes,
    cleanDownloadedTags,
    checkLibraryExists,
    hideAlreadyExisting,
  ]);

  const fetchDefaultDirsConfig = async () => {
    try {
      const res = await fetch(`${API_BASE}/config/defaults`);
      const data = await res.json();
      if (res.ok && data.success) {
        setDefaultOrganizerDraft(data.custom_organizer_dir || '');
        setDefaultPlayerDraft(data.custom_player_dir || data.default_player_dir || '');
        setDefaultPlayerDir(data.default_player_dir || '');
        setDefaultDownloadDraft(data.custom_download_dir || data.default_output_dir || '');
        setDefaultLibraryDraft(data.custom_library_dir || data.default_library_dir || '');
      }
    } catch {}
  };

  const handleSaveDefaultDirs = async () => {
    setIsSavingDefaults(true);
    try {
      const res = await fetch(`${API_BASE}/config/defaults`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          organizer_dir: defaultOrganizerDraft,
          player_dir: defaultPlayerDraft,
          download_dir: defaultDownloadDraft,
          library_dir: defaultLibraryDraft,
        }),
      });
      const data = await res.json().catch(() => ({}));
      if (res.ok && data.success) {
        if (data.default_scan_dir) setScanPath(data.default_scan_dir);
        if (data.default_player_dir !== undefined) setDefaultPlayerDir(data.default_player_dir);
        if (data.default_output_dir) setDownloadOutputDir(data.default_output_dir);
        if (data.default_library_dir !== undefined) setLibraryCheckDir(data.default_library_dir);
        showStatus('Default directories saved & applied!', 'success');
      } else {
        showStatus(data.detail || 'Failed to save default directories', 'error');
      }
    } catch {
      showStatus('Network error while saving default directories', 'error');
    } finally {
      setIsSavingDefaults(false);
    }
  };

  const fetchApiKeys = async () => {
    try {
      const res = await fetch(`${API_BASE}/settings/api-keys`);
      const data = await res.json();
      if (res.ok && data.success && Array.isArray(data.keys)) {
        setApiKeysList(data.keys);
        setApiKeysEnvPath(data.env_path || '');
        const drafts = {};
        data.keys.forEach((k) => {
          drafts[k.env_var] = k.value || '';
        });
        setApiKeyDrafts(drafts);
      }
    } catch (err) {
      console.error('Failed to fetch API keys:', err);
    }
  };

  const handleSaveApiKeys = async () => {
    setIsSavingApiKeys(true);
    try {
      const res = await fetch(`${API_BASE}/settings/api-keys`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ keys: apiKeyDrafts }),
      });
      const data = await res.json().catch(() => ({}));
      if (res.ok && data.success) {
        showStatus('API keys saved to local .env & applied live!', 'success');
        await Promise.all([fetchApiKeys(), fetchProviderStatuses()]);
      } else {
        showStatus(data.detail || 'Failed to save API keys', 'error');
      }
    } catch {
      showStatus('Network error while saving API keys', 'error');
    } finally {
      setIsSavingApiKeys(false);
    }
  };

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
        await fetchApiKeys();
        await fetchDefaultDirsConfig();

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
      .replace(/(?:https?|ftp):\/\/[^\s<>"')\]}]+/gi, '')
      .replace(/(?<![a-z0-9])www\.[a-z0-9-]+(?:\.[a-z0-9-]+)+(?:[/?#][^\s<>"')\]}]*)?/gi, '')
      .replace(/(?<![a-z0-9._%+-])[a-z0-9._%+-]+@[a-z0-9-]+(?:\.[a-z0-9-]+)+(?![a-z0-9])/gi, '')
      .replace(
        /(?<![a-z0-9@])(?:[a-z0-9](?:[a-z0-9-]*[a-z0-9])?\.)+(?:com|ir|net|org|co|io|info|biz|me|tv|fm|cc|xyz|site|online|music|app|gg|uk|de|fr|ru|in|ca|au|us|eu|pro|club|fun|vip|top|link|ly|be|to|sh|ws|pw|tk|ml|ga|cf|gq|su|ua|pl|nl|se|no|fi|es|it|br|jp|kr|cn|tr|pk|af|ae|az|am|ge|live|stream|download|audio|songs|media|world|today|store|shop|tech|dev|ai|page|click|mobi|asia|name|bz|cx|la|im|nu|ch|at|dk|cz|gr|hu|ro|bg|rs|hr|si|sk|lt|lv|ee|ie|pt|mx|ar|cl|pe|nz|za|id|my|sg|th|vn|ph|eg|sa|il|edu|gov|one|best|icu|cfd|sbs|cyou|buzz|rest|bar|lol|wtf|art|band|dj|radio|sound|hits)(?:\.[a-z]{2,3})?(?:[/?#][^\s<>"')\]}]*)?(?![a-z0-9])/gi,
        ''
      )
      .replace(/(?:^|(?<=[\s([{_\-,/:«»]))@[a-z0-9_]{3,}(?=$|[\s)\]}|_\-,/.:«»])/gi, '');
    for (let i = 0; i < 3; i++) {
      cleaned = cleaned.replace(/\(\s*\)|\[\s*\]|\{\s*\}|«\s*»/g, '');
    }
    cleaned = cleaned.replace(/\s*[-|_•·—–]{2,}\s*/g, ' - ').replace(/\s{2,}/g, ' ').replace(/^[\s\-|_•·—–,:;]+|[\s\-|_•·—–,:;]+$/g, '');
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
    const eligible = isLyricsOnlyFix
      ? files.filter(f => !f.tags?.synced_lyrics)
      : files;
    if (eligible.length > 0 && eligible.every(f => selectedOrganizerFiles.includes(f.file_path))) {
      setSelectedOrganizerFiles([]);
    } else {
      setSelectedOrganizerFiles(eligible.map(f => f.file_path));
      if (isLyricsOnlyFix && eligible.length < files.length) {
        showStatus(`Selected ${eligible.length} track(s) without synced LRC lyrics (skipped ${files.length - eligible.length} already synced)`, 'info', 3500);
      }
    }
  };

  const runBatchAutoMatch = async () => {
    if (selectedOrganizerFiles.length === 0) return;
    if (!anyFixSelected) {
      showStatus('Select at least one option (Metadata, Cover Photo, or Lyrics) to check.', 'warning');
      return;
    }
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
            use_gemini_final: useGeminiFinal,
            resolver_mode: resolverMode,
            fallback_to_pipeline: true,
            fix_metadata: fixOptions.metadata,
            fix_cover: fixOptions.cover,
            fix_lyrics: fixOptions.lyrics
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

  const runBatchResolveAndEmbed = async () => {
    if (selectedOrganizerFiles.length === 0) {
      showStatus('Select at least one track first.', 'warning');
      return;
    }
    if (!anyFixSelected) {
      showStatus('Select at least one option (Metadata, Cover Photo, or Lyrics) to fix.', 'warning');
      return;
    }

    const targets = [...selectedOrganizerFiles];

    // Release active playback handle if any selected file is currently playing
    if (playingFile && targets.includes(playingFile.file_path)) {
      stopAudioPlayer();
      await new Promise(resolve => setTimeout(resolve, 150));
    }

    batchPausedRef.current = false;
    batchStoppedRef.current = false;
    setIsBatchPaused(false);
    setBatchState('saving');
    setBatchProgress({
      current: 0,
      total: targets.length,
      text: `Resolving & embedding ${targets.length} track(s)...`
    });
    showStatus(`Resolving official metadata for ${targets.length} track(s)...`, 'info');

    let completed = 0;
    let embeddedCount = 0;
    let skippedCount = 0;
    let firstError = '';
    const succeededPaths = [];
    const CONCURRENCY = 3;
    let cursor = 0;

    const worker = async () => {
      while (cursor < targets.length) {
        await waitIfPaused();
        if (batchStoppedRef.current) break;

        const filePath = targets[cursor++];
        if (!filePath) break;
        const shortName = filePath.split(/[/\\]/).pop() || filePath;
        setBatchProgress(prev => ({
          ...prev,
          text: `Resolving & embedding (${completed + 1}/${targets.length}): ${shortName}`
        }));

        const controller = new AbortController();
        batchAbortControllerRef.current = controller;

        try {
          // Step 1: Run the exact same /api/identify engine as Auto-Match (official + pipeline fallback)
          const idRes = await fetch(`${API_BASE}/identify`, {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            signal: controller.signal,
            body: JSON.stringify({
              file_path: filePath,
              pipeline: pipelineOrder.filter(s => s.enabled).map(s => s.id),
              use_gemini_final: useGeminiFinal,
              resolver_mode: resolverMode,
              fallback_to_pipeline: true,
              fix_metadata: fixOptions.metadata,
              fix_cover: fixOptions.cover,
              fix_lyrics: fixOptions.lyrics
            })
          });
          const idData = await idRes.json().catch(() => ({}));
          if (!idRes.ok || !idData.success || !idData.metadata) {
            skippedCount++;
            if (!firstError) {
              firstError = idData.detail || idData.error || `No match found (HTTP ${idRes.status})`;
            }
            continue;
          }

          // Step 2: Embed the matched tags / cover / lyrics using the exact same /api/write-tags flow
          const existingFile = files.find(f => f.file_path === filePath);
          const origTags = existingFile?.tags || {};
          const prop = idData.metadata;
          const mergedMetadata = {
            ...origTags,
            ...(fixOptions.metadata ? prop : {}),
            lyrics: fixOptions.lyrics ? (prop.lyrics || origTags.lyrics || '') : (origTags.lyrics || ''),
            synced_lyrics: fixOptions.lyrics ? (prop.synced_lyrics || origTags.synced_lyrics || '') : (origTags.synced_lyrics || ''),
          };
          const coverUrlToSave = fixOptions.cover ? (prop.cover_url || null) : null;
          const saveRes = await fetch(`${API_BASE}/write-tags`, {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            signal: controller.signal,
            body: JSON.stringify({
              file_path: filePath,
              metadata: mergedMetadata,
              cover_url: coverUrlToSave,
              organize: fixOptions.metadata ? organizeEnabled : false,
              organize_pattern: organizeEnabled
                ? (organizePattern || '{artist}/{album} ({year})/{track_number:02d} - {title}')
                : '{artist} - {title}',
              output_directory: customOutDir || null,
            })
          });
          const saveData = await saveRes.json().catch(() => ({}));
          if (saveRes.ok && saveData.success) {
            embeddedCount++;
            succeededPaths.push(filePath);
            const finalPath = saveData.saved_path || filePath;
            markFileModified(finalPath, filePath);
            syncPlayingFileMetadata(filePath, {
              ...mergedMetadata,
              has_cover: coverUrlToSave ? true : origTags.has_cover,
            }, finalPath);
          } else {
            skippedCount++;
            if (!firstError) {
              firstError = saveData.detail || saveData.error || `Failed to write tags (HTTP ${saveRes.status})`;
            }
          }
        } catch (err) {
          if (err.name === 'AbortError') break;
          skippedCount++;
          if (!firstError) firstError = err.message || 'Network error';
          console.error(`Batch resolve-and-embed error for ${shortName}:`, err);
        } finally {
          completed++;
          setBatchProgress(prev => ({
            ...prev,
            current: completed,
            text: `Processed ${completed}/${targets.length}: ${shortName}`
          }));
          if (batchAbortControllerRef.current === controller) {
            batchAbortControllerRef.current = null;
          }
        }
      }
    };

    await Promise.all(
      Array.from({ length: Math.min(CONCURRENCY, targets.length) }, () => worker())
    );

    const wasStopped = batchStoppedRef.current;
    batchPausedRef.current = false;
    batchStoppedRef.current = false;
    setIsBatchPaused(false);
    setBatchState('idle');

    if (succeededPaths.length > 0) {
      setDetailCoverTick(t => t + 1);
      setSelectedOrganizerFiles(prev => prev.filter(p => !succeededPaths.includes(p)));
      setBatchMatches(prev => {
        const next = { ...prev };
        succeededPaths.forEach(p => delete next[p]);
        return next;
      });
      if (selectedFile && succeededPaths.includes(selectedFile.file_path)) {
        setSelectedFile(null);
        setEditedMeta(null);
        setEditedFileStem('');
      }
      if (scanPath) {
        await performScan(scanPath);
      }
    }

    if (wasStopped) {
      showStatus(`Stopped: embedded official metadata into ${embeddedCount} track(s)`, 'warning');
    } else if (embeddedCount > 0) {
      showStatus(
        `Embedded official metadata into ${embeddedCount} of ${targets.length} track(s)` +
        (skippedCount > 0 ? ` (${skippedCount} skipped)` : ''),
        'success'
      );
    } else {
      showStatus(
        firstError
          ? `Could not auto-embed selected tracks: ${firstError}`
          : 'No tracks met the confidence threshold for auto-embedding. Try previewing individually.',
        'warning'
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
      await new Promise(resolve => setTimeout(resolve, 150));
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
          cover_url: fixOptions.cover ? (mergedMetadata.cover_url || null) : null,
          organize: Boolean(organizeEnabled && fixOptions.metadata),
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
      if (selectedFile && succeededFiles.includes(selectedFile.file_path)) {
        setSelectedFile(null);
        setEditedMeta(null);
        setEditedFileStem('');
        setShowDiffModal(false);
      }
      performScan(scanPath);
    }
  };

  // Scan directory on load: use saved path, or default to the directory the exe is in
  useEffect(() => {
    const savedPath = localStorage.getItem('scanPath');
    if (savedPath) {
      setScanPath(savedPath);
      performScan(savedPath);
      return;
    }
    fetch(`${API_BASE}/config/defaults`)
      .then((res) => res.json())
      .then((data) => {
        if (data?.success && data.default_scan_dir) {
          setScanPath(data.default_scan_dir);
          performScan(data.default_scan_dir);
        }
      })
      .catch(() => {});
  }, []);

  const showStatus = (text, type = 'info', timeout = 5000) => {
    setStatusMessage({ type, text });
    if (timeout > 0) {
      setTimeout(() => {
        setStatusMessage(prev => prev.text === text ? { type: '', text: '' } : prev);
      }, timeout);
    }
  };

  const browseForFolder = async (initialDir, title, onSelect) => {
    setIsBrowsingFolder(true);
    try {
      const res = await fetch(`${API_BASE}/browse-folder`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ initial_dir: initialDir || null, title })
      });
      const data = await res.json().catch(() => ({}));
      if (res.ok && data.success) {
        if (data.path && !data.cancelled) {
          onSelect(data.path);
        }
      } else {
        showStatus(data.detail || 'Could not open folder browser', 'error');
      }
    } catch (err) {
      showStatus('Failed to open folder browser', 'error');
    } finally {
      setIsBrowsingFolder(false);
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
        if (playingFile && !playingFile.is_remote_stream) {
          const fresh = data.files.find((f) => f.file_path === playingFile.file_path);
          if (fresh) {
            setPlayingFile((prev) => (prev && prev.file_path === fresh.file_path ? { ...prev, tags: fresh.tags } : prev));
            setPlayingCoverTick((t) => t + 1);
          }
        }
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
          resolver_mode: resolverMode,
          fallback_to_pipeline: true,
          fix_metadata: fixOptions.metadata,
          fix_cover: fixOptions.cover,
          fix_lyrics: fixOptions.lyrics,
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
  const [isMovingFiles, setIsMovingFiles] = useState(false);
  const [showOrgBatchEditModal, setShowOrgBatchEditModal] = useState(false);
  const [orgBatchDraft, setOrgBatchDraft] = useState({});
  const [orgBatchPlaceholders, setOrgBatchPlaceholders] = useState({});
  const [isSavingOrgBatchEdit, setIsSavingOrgBatchEdit] = useState(false);

  const openOrganizerBatchTagEditor = () => {
    if (selectedOrganizerFiles.length === 0) return;
    const selectedSet = new Set(selectedOrganizerFiles);
    const chosen = files.filter((f) => selectedSet.has(f.file_path));
    const fields = ['artist', 'album', 'album_artist', 'genre', 'year', 'disc_number'];
    const draft = {};
    const placeholders = {};
    fields.forEach((field) => {
      const vals = [...new Set(chosen.map((f) => String(f.tags?.[field] || '').trim()))];
      draft[field] = '';
      if (vals.length === 1 && vals[0]) {
        placeholders[field] = `Current (all): ${vals[0]}`;
      } else if (vals.length > 1) {
        placeholders[field] = '<Multiple values — leave empty to keep>';
      } else {
        placeholders[field] = 'Leave empty to keep unchanged';
      }
    });
    setOrgBatchDraft(draft);
    setOrgBatchPlaceholders(placeholders);
    setShowOrgBatchEditModal(true);
  };

  const handleSaveOrganizerBatchPatch = async () => {
    if (selectedOrganizerFiles.length === 0 || isSavingOrgBatchEdit) return;
    const patch = {};
    Object.entries(orgBatchDraft || {}).forEach(([k, v]) => {
      if (typeof v === 'string' && v.trim() !== '') patch[k] = v.trim();
    });
    if (Object.keys(patch).length === 0) {
      showStatus('Enter at least one field to update across selected tracks.', 'warning');
      return;
    }
    setIsSavingOrgBatchEdit(true);
    try {
      const res = await fetch(`${API_BASE}/batch-patch-tags`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ file_paths: selectedOrganizerFiles, patch }),
      });
      const data = await res.json().catch(() => ({}));
      if (res.ok && data.updated_count > 0) {
        (data.updated_paths || []).forEach((fp) => {
          markFileModified(fp, fp);
          syncPlayingFileMetadata(fp, patch);
        });
        setShowOrgBatchEditModal(false);
        showStatus(
          `Updated metadata on ${data.updated_count} track(s)` +
            (data.failed_count > 0 ? ` (${data.failed_count} failed)` : ''),
          data.failed_count > 0 ? 'warning' : 'success'
        );
        if (scanPath) await performScan(scanPath);
      } else {
        showStatus(data.detail || 'Could not update selected tracks', 'error');
      }
    } catch {
      showStatus('Network error while batch-updating tags', 'error');
    } finally {
      setIsSavingOrgBatchEdit(false);
    }
  };

  const handleMoveOrganizerFiles = (pathsToMove) => {
    if (!Array.isArray(pathsToMove) || pathsToMove.length === 0 || isMovingFiles) return;
    browseForFolder(
      scanPath || defaultLibraryDraft || '',
      `Move ${pathsToMove.length} Track(s) To Folder`,
      async (chosenDir) => {
        if (!chosenDir) return;
        setIsMovingFiles(true);
        showStatus(`Moving ${pathsToMove.length} track(s) to ${chosenDir}...`, 'info', 0);
        try {
          if (playingFile && pathsToMove.includes(playingFile.file_path)) {
            stopAudioPlayer();
            await new Promise((r) => setTimeout(r, 150));
          }
          const res = await fetch(`${API_BASE}/move-files`, {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({
              file_paths: pathsToMove,
              destination_dir: chosenDir,
            }),
          });
          const data = await res.json().catch(() => ({}));
          if (res.ok && data.moved_count > 0) {
            const movedOldSet = new Set((data.moved || []).map((m) => m.old_path));
            setSelectedOrganizerFiles((prev) => prev.filter((p) => !movedOldSet.has(p)));
            if (selectedFile && movedOldSet.has(selectedFile.file_path)) {
              setSelectedFile(null);
              setEditedMeta(null);
              setEditedFileStem('');
              setShowDiffModal(false);
            }
            showStatus(
              `Moved ${data.moved_count} track(s) to ${chosenDir}` +
                (data.failed?.length ? ` (${data.failed.length} failed)` : ''),
              data.failed?.length ? 'warning' : 'success'
            );
            if (scanPath) {
              await performScan(scanPath);
            }
          } else {
            showStatus(data.detail || data.failed?.[0]?.error || 'Failed to move track(s)', 'error');
          }
        } catch {
          showStatus('Network error while moving track(s)', 'error');
        } finally {
          setIsMovingFiles(false);
        }
      }
    );
  };
  const [isCleaningLinks, setIsCleaningLinks] = useState(false);
  const [duplicateGroups, setDuplicateGroups] = useState([]);
  const [duplicateCount, setDuplicateCount] = useState(0);
  const [isCheckingDuplicates, setIsCheckingDuplicates] = useState(false);
  const [showDuplicateModal, setShowDuplicateModal] = useState(false);
  const [selectedDuplicatesToRemove, setSelectedDuplicatesToRemove] = useState([]);

  const cleanLinksFromFiles = async (filePaths) => {
    if (!filePaths || filePaths.length === 0) return;
    if (playingFile && filePaths.includes(playingFile.file_path)) {
      stopAudioPlayer();
    }
    setIsCleaningLinks(true);
    showStatus(`Purging links & domains from ${filePaths.length} track(s)...`, 'info', 0);
    try {
      const res = await fetch(`${API_BASE}/clean-links`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ file_paths: filePaths, clean_filenames: true })
      });
      const data = await res.json().catch(() => ({}));
      if (res.ok) {
        const cleanedResults = (data.results || []).filter(r => r.success && (r.cleaned_fields?.length > 0 || r.moved));
        cleanedResults.forEach(r => markFileModified(r.saved_path || r.original_path, r.original_path));
        if (selectedFile && cleanedResults.some(r => r.original_path === selectedFile.file_path)) {
          setSelectedFile(null);
          setEditedMeta(null);
          setEditedFileStem('');
          setShowDiffModal(false);
        }
        if (data.cleaned > 0) {
          showStatus(
            `Purged links/domains from ${data.cleaned} track(s)${data.failed ? ` (${data.failed} failed)` : ''}!`,
            data.failed ? 'warning' : 'success'
          );
          performScan(scanPath);
        } else if (data.failed > 0) {
          showStatus(`Link cleanup failed for ${data.failed} track(s)`, 'error');
        } else {
          showStatus('No links or domains found in the selected track(s).', 'info');
        }
      } else {
        showStatus(data.detail || 'Failed to clean links from tracks', 'error');
      }
    } catch (err) {
      console.error('Clean links failed:', err);
      showStatus('Failed to connect to backend API', 'error');
    } finally {
      setIsCleaningLinks(false);
    }
  };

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

  const discardSavedMatch = (filePath) => {
    if (!filePath) return;
    setBatchMatches(prev => {
      if (!prev[filePath]) return prev;
      const next = { ...prev };
      delete next[filePath];
      return next;
    });
    if (selectedFile?.file_path === filePath && showDiffModal) {
      setShowDiffModal(false);
      setProposedMeta(null);
    }
  };

  const openNextSavedMatch = (excludePath = null) => {
    const nextPath = Object.keys(batchMatches).find(p => p !== excludePath);
    if (!nextPath) {
      setShowDiffModal(false);
      setProposedMeta(null);
      return;
    }
    const nextFile = files.find(f => f.file_path === nextPath);
    if (nextFile && batchMatches[nextPath]) {
      openDiffPanel(nextFile, { ...nextFile.tags }, batchMatches[nextPath]);
    }
  };

  const autoIdentify = async (file, forceQuery = null, options = {}) => {
    if (!file?.file_path) return;
    if (!anyFixSelected) {
      showStatus('Select at least one option (Metadata, Cover Photo, or Lyrics) to check.', 'warning');
      return;
    }
    if (identifyingPaths[file.file_path]) return;

    const { openWhenDone = false } = options;
    setIdentifyingPaths(prev => ({ ...prev, [file.file_path]: true }));
    setIsIdentifying(true);
    showStatus(`Auto-matching: ${file.file_name}...`, 'info', 2500);
    try {
      const payload = { 
        file_path: file.file_path,
        pipeline: pipelineOrder.filter(s => s.enabled).map(s => s.id),
        use_gemini_final: useGeminiFinal,
        resolver_mode: resolverMode,
        fallback_to_pipeline: true,
        fix_metadata: fixOptions.metadata,
        fix_cover: fixOptions.cover,
        fix_lyrics: fixOptions.lyrics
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
      
      if (res.ok && data.success && data.metadata) {
        // Always save match so user can queue multiple songs and review/confirm/discard each at their own pace
        setBatchMatches(prev => ({ ...prev, [file.file_path]: data.metadata }));
        if (openWhenDone) {
          openDiffPanel(file, { ...file.tags }, data.metadata);
          showStatus('Track identified. Review changes before saving.', 'success');
        } else {
          showStatus(`Match saved for "${file.file_name}" — click Review to confirm or discard.`, 'success');
        }
      } else {
        showStatus(data.detail || `Could not identify "${file.file_name}"`, 'error');
      }
    } catch (err) {
      showStatus('Connection to api failed', 'error');
    } finally {
      setIdentifyingPaths(prev => {
        const next = { ...prev };
        delete next[file.file_path];
        if (Object.keys(next).length === 0) setIsIdentifying(false);
        return next;
      });
    }
  };

  const geminiIdentify = async (file) => {
    if (!file) return;
    setIsIdentifying(true);
    showStatus(`Asking Gemini AI to identify: ${file.file_name}...`, 'info', 0);
    try {
      const res = await fetch(`${API_BASE}/gemini-extract`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ file_path: file.file_path })
      });
      const data = await res.json().catch(() => ({}));
      if (res.ok && data.success && data.metadata) {
        openDiffPanel(file, { ...file.tags }, data.metadata);
        showStatus('Gemini identified track metadata. Review changes before saving.', 'success');
      } else {
        showStatus(data.detail || 'Gemini could not identify track', 'error');
      }
    } catch (err) {
      showStatus('Connection to API failed', 'error');
    } finally {
      setIsIdentifying(false);
    }
  };

  const saveTags = async (metadata, coverUrl = undefined, doOrganize = null, patternOverride = null) => {
    cancelPendingAutoCheck();
    // Release active audio handle if saving/moving the currently playing track
    if (playingFile && selectedFile && playingFile.file_path === selectedFile.file_path) {
      stopAudioPlayer();
    }
    setIsSaving(true);
    showStatus('Writing tags and saving...', 'info', 0);
    try {
      const resolvedCoverUrl = coverUrl !== undefined ? coverUrl : (metadata.cover_url || null);
      const payload = {
        file_path: selectedFile.file_path,
        metadata: metadata,
        cover_url: resolvedCoverUrl,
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

  // Synced Lyrics Helpers (parser, timestamp shifter, plain converter, finder & tap-to-sync)
  const formatLrcTimestamp = (seconds) => {
    const clamped = Math.max(0, Number(seconds) || 0);
    const totalCs = Math.round(clamped * 100);
    const mins = Math.floor(totalCs / 6000);
    const secs = Math.floor((totalCs % 6000) / 100);
    const cs = totalCs % 100;
    return `[${mins.toString().padStart(2, '0')}:${secs.toString().padStart(2, '0')}.${cs.toString().padStart(2, '0')}]`;
  };

  const parseLrcText = (lrcText) => {
    if (!lrcText) return [];
    const lines = lrcText.split('\n');
    const syncPoints = [];
    const pattern = /\[(\d{1,2}):(\d{2})(?:[.:](\d{1,3}))?\](.*)/;
    
    for (let line of lines) {
      const match = pattern.exec(line.trim());
      if (match) {
        const mins = parseInt(match[1], 10);
        const secs = parseInt(match[2], 10);
        const frac = match[3] || '00';
        const ms = parseInt(frac.padEnd(3, '0').slice(0, 3), 10);
        const totalSec = mins * 60 + secs + ms / 1000;
        const cs = Math.floor(ms / 10);
        const text = match[4].trim();
        syncPoints.push({
          time: `${mins.toString().padStart(2, '0')}:${secs.toString().padStart(2, '0')}.${cs.toString().padStart(2, '0')}`,
          seconds: totalSec,
          text
        });
      }
    }
    syncPoints.sort((a, b) => a.seconds - b.seconds);
    return syncPoints;
  };

  const shiftLrcLocally = (offsetMs) => {
    const current = editedMeta?.synced_lyrics || '';
    if (!current.trim()) return;
    const tagRe = /\[(\d{1,2}):(\d{2})(?:[.:](\d{1,3}))?\]/g;
    const shifted = current.split('\n').map(line =>
      line.replace(tagRe, (_m, mStr, sStr, fStr) => {
        const ms = fStr ? parseInt(fStr.padEnd(3, '0').slice(0, 3), 10) : 0;
        const nextMs = Math.max(0, (parseInt(mStr, 10) * 60 + parseInt(sStr, 10)) * 1000 + ms + offsetMs);
        return formatLrcTimestamp(nextMs / 1000);
      })
    ).join('\n');
    handleFieldChange('synced_lyrics', shifted);
    showStatus(`Shifted synced lyrics by ${offsetMs > 0 ? '+' : ''}${(offsetMs / 1000).toFixed(2)}s`, 'info', 2000);
  };

  const copySyncedToPlain = () => {
    const current = editedMeta?.synced_lyrics || '';
    if (!current.trim()) return;
    const plain = current
      .split('\n')
      .filter(l => !/^\[(ar|ti|al|by|offset|length|re|ve):/i.test(l.trim()))
      .map(l => l.replace(/\[(\d{1,2}):(\d{2})(?:[.:](\d{1,3}))?\]/g, '').trim())
      .filter(Boolean)
      .join('\n');
    handleFieldChange('lyrics', plain);
    showStatus('Extracted plain lyrics from synced LRC.', 'success', 2500);
  };

  const handleFindLyrics = async (customQuery = '') => {
    if (!selectedFile) return;
    setIsSearchingLyrics(true);
    try {
      const res = await fetch(`${API_BASE}/lyrics/search`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          file_path: selectedFile.file_path,
          title: editedMeta?.title || selectedFile.tags?.title || '',
          artist: editedMeta?.artist || selectedFile.tags?.artist || '',
          album: editedMeta?.album || selectedFile.tags?.album || '',
          query: customQuery.trim(),
          limit: 8
        })
      });
      const data = await res.json().catch(() => ({}));
      if (res.ok && data.success) {
        const list = data.candidates || [];
        setLyricsCandidates(list);
        if (list.length === 0) {
          showStatus('No lyrics found. Try refining the lyrics search query.', 'warning');
        } else {
          const syncedCount = list.filter(c => c.has_synced).length;
          showStatus(`Found ${list.length} lyrics match(es)${syncedCount > 0 ? ` (${syncedCount} synced LRC)` : ''}.`, 'success');
        }
      } else {
        showStatus(data.detail || 'Lyrics search failed', 'error');
      }
    } catch {
      showStatus('Failed to connect to lyrics search API', 'error');
    } finally {
      setIsSearchingLyrics(false);
    }
  };

  const applyLyricsCandidate = (cand) => {
    if (cand.plain_lyrics) {
      handleFieldChange('lyrics', cand.plain_lyrics);
    }
    if (cand.synced_lyrics) {
      handleFieldChange('synced_lyrics', cand.synced_lyrics);
      setLyricsTab('synced');
    } else {
      setLyricsTab('plain');
    }
    setLyricsCandidates([]);
    showStatus(
      `Applied ${cand.has_synced ? 'synced LRC' : 'plain'} lyrics from ${cand.source}. Click Save Changes to embed.`,
      'success'
    );
  };

  const handleExportLrcFile = async () => {
    if (!selectedFile || !editedMeta?.synced_lyrics?.trim()) {
      showStatus('No synced lyrics available to export.', 'warning');
      return;
    }
    setIsExportingLrc(true);
    try {
      const res = await fetch(`${API_BASE}/lyrics/export-lrc`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          file_path: selectedFile.file_path,
          synced_lyrics: editedMeta.synced_lyrics
        })
      });
      const data = await res.json().catch(() => ({}));
      if (res.ok && data.success) {
        showStatus(`Exported .lrc sidecar: ${data.lrc_path.split(/[/\\]/).pop()}`, 'success');
      } else {
        showStatus(data.detail || 'Failed to export .lrc file', 'error');
      }
    } catch {
      showStatus('Failed to export .lrc file', 'error');
    } finally {
      setIsExportingLrc(false);
    }
  };

  const seekToLyricLine = async (seconds) => {
    if (!selectedFile) return;
    const isThisTrack = playingFile?.file_path === selectedFile.file_path;
    if (!isThisTrack) {
      await playTrack(selectedFile);
      setTimeout(() => commitSeek(seconds), 250);
    } else {
      commitSeek(seconds);
      if (!isPlaying && audioRef.current) {
        audioRef.current.play().catch(() => {});
      }
    }
  };

  const initSyncStudioFromPlain = () => {
    const sourceText = (editedMeta?.lyrics || '').trim() ||
      (editedMeta?.synced_lyrics || '')
        .split('\n')
        .map(l => l.replace(/\[(\d{1,2}):(\d{2})(?:[.:](\d{1,3}))?\]/g, '').trim())
        .filter(Boolean)
        .join('\n');
    const lines = sourceText.split('\n').map(l => l.trim()).filter(Boolean);
    setSyncStudioLines(lines);
    setSyncStudioTimestamps({});
    setSyncStudioIndex(0);
  };

  const openSyncStudioTab = () => {
    setLyricsTab('studio');
    if (syncStudioLines.length === 0) {
      initSyncStudioFromPlain();
    }
  };

  const stampCurrentStudioLine = async () => {
    if (!selectedFile || syncStudioIndex >= syncStudioLines.length) return;
    const isThisTrack = playingFile?.file_path === selectedFile.file_path;
    if (!isThisTrack) {
      await playTrack(selectedFile);
    }
    const nowSec = audioRef.current ? audioRef.current.currentTime : audioCurrentTime;
    setSyncStudioTimestamps(prev => ({ ...prev, [syncStudioIndex]: nowSec }));
    setSyncStudioIndex(prev => Math.min(prev + 1, syncStudioLines.length));
  };

  const undoStudioStamp = () => {
    if (syncStudioIndex <= 0) return;
    const prevIdx = syncStudioIndex - 1;
    setSyncStudioIndex(prevIdx);
    setSyncStudioTimestamps(prev => {
      const next = { ...prev };
      delete next[prevIdx];
      return next;
    });
  };

  const applySyncStudioToLrc = () => {
    const stampedEntries = syncStudioLines
      .map((line, idx) => ({ line, sec: syncStudioTimestamps[idx] }))
      .filter(item => item.sec !== undefined);
    if (stampedEntries.length === 0) {
      showStatus('Stamp at least one line before applying.', 'warning');
      return;
    }
    const lrc = stampedEntries.map(item => `${formatLrcTimestamp(item.sec)}${item.line}`).join('\n');
    handleFieldChange('synced_lyrics', lrc);
    if (!editedMeta?.lyrics?.trim()) {
      handleFieldChange('lyrics', syncStudioLines.join('\n'));
    }
    setLyricsTab('synced');
    showStatus(`Generated synced LRC (${stampedEntries.length} lines). Click Save Changes to embed.`, 'success');
  };

  // Format Converters
  const handleToggleTranscodeSelect = (filePath) => {
    setSelectedTranscodeFiles(prev => 
      prev.includes(filePath) 
        ? prev.filter(f => f !== filePath)
        : [...prev, filePath]
    );
  };

  const isNonMp3File = (f) => {
    const fmt = String(f.format || '').toLowerCase();
    const name = String(f.file_name || '').toLowerCase();
    return fmt !== 'mp3' && !name.endsWith('.mp3');
  };

  const transcoderVisibleFiles = nonMp3Only ? files.filter(isNonMp3File) : files;

  const handleToggleTranscodeSelectAll = () => {
    if (transcoderVisibleFiles.length > 0 && transcoderVisibleFiles.every(f => selectedTranscodeFiles.includes(f.file_path))) {
      setSelectedTranscodeFiles([]);
    } else {
      setSelectedTranscodeFiles(transcoderVisibleFiles.map(f => f.file_path));
    }
  };

  const handleToggleNonMp3Only = (checked) => {
    setNonMp3Only(checked);
    if (checked) {
      const nonMp3Paths = files.filter(isNonMp3File).map(f => f.file_path);
      setSelectedTranscodeFiles(nonMp3Paths);
    }
  };

  const handleTranscodeBatch = async () => {
    if (selectedTranscodeFiles.length === 0) {
      showStatus('Please select files to convert', 'warning');
      return;
    }

    showStatus(`Starting conversion of ${selectedTranscodeFiles.length} file(s) at highest quality...`, 'info', 0);
    
    for (const filePath of selectedTranscodeFiles) {
      setTranscodeProgress(prev => ({ ...prev, [filePath]: 'converting' }));
      try {
        const res = await fetch(`${API_BASE}/convert`, {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({
            file_path: filePath,
            target_format: targetFormat,
            bitrate: '320k',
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
      <header className="header glassify">
        <div className="logo">
          Aion <span className="logo-sub">Track Organizer</span>
        </div>
        
        <nav className="nav-tabs">
          <button 
            className={`nav-tab ${activeTab === 'organizer' ? 'active' : ''}`}
            onClick={() => switchTab('organizer')}
          >
            <Music size={16} /> Organizer
          </button>
          <button 
            className={`nav-tab ${activeTab === 'player' ? 'active' : ''}`}
            onClick={() => switchTab('player')}
          >
            <Headphones size={16} /> Player
          </button>
          <button 
            className={`nav-tab ${activeTab === 'downloader' ? 'active' : ''}`}
            onClick={() => switchTab('downloader')}
          >
            <Download size={16} /> Downloader
          </button>
          <button 
            className={`nav-tab ${activeTab === 'transcoder' ? 'active' : ''}`}
            onClick={() => switchTab('transcoder')}
          >
            <FileAudio size={16} /> Transcoder
          </button>
          <button 
            className={`nav-tab ${activeTab === 'settings' ? 'active' : ''}`}
            onClick={() => switchTab('settings')}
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
          <button
            type="button"
            className="btn-xs"
            onClick={async () => {
              if (!window.confirm('Stop the Aion Track Organizer background server?')) return;
              try {
                await fetch(`${API_BASE}/shutdown`, { method: 'POST' });
                showStatus('Server stopped. You can close this browser tab.', 'info', 0);
              } catch {
                showStatus('Server stopped.', 'info', 0);
              }
            }}
            title="Quit Aion Track Organizer background server"
          >
            <Power size={13} /> Quit
          </button>
        </div>
      </header>

      {/* WORKSPACE AREA */}
      <main className="main-workspace">
        
        {/* LEFT PANEL - LIBRARY SCANNER & LIST (Kept mounted so scroll & state are preserved across tab switches) */}
        <section
          className="left-panel"
          style={{ display: activeTab === 'downloader' || activeTab === 'player' ? 'none' : undefined }}
        >
          
          {/* Scanner Path Input */}
          <div className="glass-panel scanner-bar">
            <FolderOpen size={20} className="text-muted" />
            <input 
              type="text" 
              className="input-text"
              placeholder="Enter absolute directory path (e.g. C:\Users\Username\Downloads)"
              value={scanPath}
              onChange={(e) => setScanPath(e.target.value)}
              onKeyDown={(e) => { if (e.key === 'Enter' && scanPath.trim()) performScan(scanPath); }}
            />
            <button
              type="button"
              className="btn-secondary"
              disabled={isBrowsingFolder || isScanning}
              onClick={() => browseForFolder(scanPath, 'Select Music Folder to Scan', (chosen) => {
                setScanPath(chosen);
                performScan(chosen);
              })}
              title="Browse for a folder on your computer"
            >
              <FolderOpen size={16} />
              {isBrowsingFolder ? 'Opening...' : 'Browse'}
            </button>
            <button 
              className="btn-primary"
              disabled={isScanning}
              onClick={() => performScan(scanPath)}
            >
              {isScanning ? <RefreshCw className="animate-spin" size={16} /> : <Search size={16} />}
              {isScanning ? 'Scanning...' : 'Scan Directory'}
            </button>
          </div>

          {/* Batch Actions Panel */}
          {selectedOrganizerFiles.length > 0 && (
            <div className="glass-panel p-4 flex flex-col gap-2" style={{ borderLeft: '4px solid var(--accent-primary)', marginBottom: '0.5rem' }}>
              <div className="flex justify-between items-center flex-wrap gap-2">
                <span className="text-sm font-semibold text-primary">
                  {selectedOrganizerFiles.length} track(s) selected
                </span>
                <div className="fix-options-row" role="group" aria-label="What to check and fix">
                  <span className="text-xxs text-muted font-semibold">Check & Fix:</span>
                  <label className="fix-option-checkbox">
                    <input type="checkbox" checked={allFixSelected} onChange={() => toggleFixOption('all')} />
                    <span>All</span>
                  </label>
                  <label className="fix-option-checkbox">
                    <input type="checkbox" checked={fixOptions.metadata} onChange={() => toggleFixOption('metadata')} />
                    <span>Metadata</span>
                  </label>
                  <label className="fix-option-checkbox">
                    <input type="checkbox" checked={fixOptions.cover} onChange={() => toggleFixOption('cover')} />
                    <span>Cover Photo</span>
                  </label>
                  <label className="fix-option-checkbox">
                    <input type="checkbox" checked={fixOptions.lyrics} onChange={() => toggleFixOption('lyrics')} />
                    <span>Lyrics</span>
                  </label>
                </div>
              </div>
              <div className="flex justify-end items-center">
                <div className="flex gap-2 flex-wrap">
                  <button 
                    className="btn-primary text-xs" 
                    style={{ padding: '0.4rem 0.8rem' }}
                    disabled={batchState !== 'idle'}
                    onClick={runBatchResolveAndEmbed}
                    title="Search official websites for each selected track and embed matched tags & cover art directly"
                  >
                    <CheckCircle2 size={12} /> Resolve & Embed Selected
                  </button>
                  <button 
                    className="btn-secondary text-xs" 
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
                    style={{ padding: '0.4rem 0.8rem' }}
                    disabled={batchState !== 'idle' || isCleaningLinks}
                    onClick={() => cleanLinksFromFiles(selectedOrganizerFiles)}
                    title="Strip all URLs, domain names, emails, and Telegram handles from every tag frame and filename"
                  >
                    <Link2 size={12} /> {isCleaningLinks ? 'Cleaning...' : 'Clean Links'}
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
                    className="btn-secondary text-xs" 
                    style={{ padding: '0.4rem 0.8rem' }}
                    disabled={batchState !== 'idle' || isSavingOrgBatchEdit}
                    onClick={openOrganizerBatchTagEditor}
                    title="Batch edit Artist, Album, Genre, Year, etc. across all selected tracks"
                  >
                    <Edit3 size={12} /> Edit Tags Selected
                  </button>
                  <button 
                    className="btn-secondary text-xs" 
                    style={{ padding: '0.4rem 0.8rem' }}
                    disabled={batchState !== 'idle' || isMovingFiles}
                    onClick={() => handleMoveOrganizerFiles(selectedOrganizerFiles)}
                    title="Move all selected audio files to another folder"
                  >
                    <FolderInput size={12} /> {isMovingFiles ? 'Moving...' : 'Move Selected'}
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
                        transform: `scaleX(${batchProgress.total > 0 ? batchProgress.current / batchProgress.total : 0})`
                      }}
                    ></div>
                  </div>
                </div>
              )}
            </div>
          )}

          {/* Scanned Tracks List */}
          <div className="glass-panel file-list-container" ref={leftListScrollRef}>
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
                  <div className="flex items-center gap-2 flex-wrap">
                    <select
                      className="detail-input text-xs"
                      style={{ width: 'auto', padding: '0.2rem 0.45rem' }}
                      value={orgSortBy}
                      onChange={(e) => setOrgSortBy(e.target.value)}
                      title="Sort Organizer tracks"
                    >
                      <option value="file_name">Sort: File Name</option>
                      <option value="title">Sort: Title</option>
                      <option value="artist">Sort: Artist</option>
                      <option value="size">Sort: Size</option>
                      <option value="lyrics">Sort: Lyrics</option>
                    </select>
                    <button
                      type="button"
                      className="btn-xs font-mono"
                      onClick={() => setOrgSortDir(d => (d === 'asc' ? 'desc' : 'asc'))}
                      title={orgSortDir === 'asc' ? 'Ascending (click for Z–A)' : 'Descending (click for A–Z)'}
                    >
                      {orgSortBy === 'size'
                        ? (orgSortDir === 'asc' ? '↑ Small' : '↓ Large')
                        : (orgSortDir === 'asc' ? 'A→Z' : 'Z→A')}
                    </button>
                    {files.some(f => f.has_links) && (
                      <button
                        className="btn-xs"
                        style={{ borderColor: 'rgba(245, 158, 11, 0.45)', color: '#fbbf24' }}
                        onClick={() => cleanLinksFromFiles(files.filter(f => f.has_links).map(f => f.file_path))}
                        disabled={isCleaningLinks || batchState !== 'idle'}
                        title="Remove all links, domains, and URL frames from every track with detected links"
                      >
                        <Link2 size={11} />
                        {isCleaningLinks
                          ? 'Cleaning Links...'
                          : `Clean All Links (${files.filter(f => f.has_links).length})`}
                      </button>
                    )}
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
                  <span>Tags Info</span>
                  <span>Action</span>
                </div>
                
                {sortedOrganizerFiles.map((file) => {
                  const isUnsaved = hasUnsavedEdits(file);
                  const modInfo = modifiedFiles[file.file_path];
                  const isThisPlaying = playingFile?.file_path === file.file_path;
                  return (
                  <div 
                    key={file.file_path} 
                    className={`file-row ${selectedFile?.file_path === file.file_path ? 'selected' : ''} ${isThisPlaying ? 'playing' : ''}`}
                    onClick={() => handleSelectFile(file)}
                    onDoubleClick={() => playTrack(file)}
                    title="Click to inspect · Double-click to play in app"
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
                      </div>
                    </div>
                    
                    <span>{file.file_size_mb} MB</span>
                    
                    <div className="flex items-center gap-1.5" style={{ flexWrap: 'nowrap', overflow: 'hidden' }}>
                      <span className="org-mod-slot">
                        {isUnsaved ? (
                          <span className="org-unsaved-icon" title="Track has unsaved changes in the editor" aria-label="Unsaved">
                            <AlertTriangle size={13} />
                          </span>
                        ) : modInfo ? (
                          <span
                            className="org-mod-check"
                            title={`Modified on ${new Date(modInfo.modifiedAt).toLocaleString()}`}
                            aria-label="Modified"
                          >
                            <CheckCircle2 size={14} />
                          </span>
                        ) : null}
                      </span>

                      {file.tags.synced_lyrics ? (
                        <span className="badge badge-lyrics" title="Synced LRC lyrics embedded">LRC</span>
                      ) : file.tags.lyrics ? (
                        <span className="badge badge-lrc-plain" title="Plain (unsynced) lyrics embedded">LRC</span>
                      ) : null}

                      {batchMatches[file.file_path] && (
                        <span className="badge badge-identified flex items-center gap-1" style={{ borderColor: 'var(--accent-cyan)', color: 'var(--accent-cyan)', background: 'rgba(6, 182, 212, 0.1)' }}>
                          <Sparkles size={10} /> Ready
                        </span>
                      )}

                      {file.has_links && (
                        <span
                          className="badge badge-dup-warning flex items-center gap-1"
                          title={`Links/domains detected in: ${(file.link_fields || []).join(', ')}`}
                        >
                          <Link2 size={10} /> Links
                        </span>
                      )}

                      {!file.tags.title && (
                        <span className="badge badge-unidentified">Missing</span>
                      )}
                    </div>

                    <div onClick={(e) => e.stopPropagation()} className="flex items-center gap-1">
                      {batchMatches[file.file_path] ? (
                        <>
                          <button 
                            className="btn-primary text-xs"
                            style={{ padding: '0.28rem 0.6rem' }}
                            onClick={() => {
                              openDiffPanel(file, { ...file.tags }, batchMatches[file.file_path]);
                            }}
                            title="Review & confirm saved match"
                          >
                            Review
                          </button>
                          <button
                            className="btn-icon-danger"
                            onClick={() => discardSavedMatch(file.file_path)}
                            title="Discard saved match"
                            aria-label="Discard saved match"
                          >
                            <X size={12} />
                          </button>
                        </>
                      ) : (
                        <button 
                          className="btn-secondary btn-icon-match"
                          disabled={Boolean(identifyingPaths[file.file_path])}
                          onClick={() => autoIdentify(file, null, { openWhenDone: false })}
                          title={identifyingPaths[file.file_path] ? 'Matching...' : 'Auto Match (saves result for review)'}
                          aria-label="Auto Match"
                        >
                          {identifyingPaths[file.file_path] ? <RefreshCw size={13} className="animate-spin" /> : <Sparkles size={13} />}
                        </button>
                      )}
                      <button
                        className="btn-secondary btn-icon-match"
                        disabled={isMovingFiles}
                        onClick={() => handleMoveOrganizerFiles([file.file_path])}
                        title={`Move "${file.file_name}" to another folder`}
                        aria-label={`Move ${file.file_name}`}
                      >
                        <FolderInput size={12} />
                      </button>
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
        <section
          ref={rightPanelRef}
          className={`right-panel glass-panel ${activeTab === 'downloader' || activeTab === 'player' ? 'full-page' : ''}`}
        >
          
          <div style={{ display: activeTab === 'organizer' ? 'block' : 'none' }}>
          {showDiffModal && proposedMeta ? (
              /* === INLINE DIFF / VERIFY PANEL — replaces editor when auto-match completes === */
              <div className="diff-inline-panel" key={selectedFile?.file_path || 'diff'}>
                <div className="details-header" style={{ marginBottom: '0.75rem' }}>
                  <div className="flex flex-col min-w-0">
                    <span>Verify Proposed Metadata</span>
                    <span className="text-xxs text-muted truncate">{selectedFile?.file_name}</span>
                  </div>
                  <span className="text-muted text-xs">{selectedFile?.format}</span>
                </div>
                {proposedMeta.sources_used && proposedMeta.sources_used.length > 0 && (
                  <div className="flex flex-wrap items-center gap-1 mb-2">
                    {proposedMeta.confidence !== undefined && proposedMeta.confidence !== null && (
                      <span
                        className="badge"
                        style={{
                          fontSize: '0.68rem',
                          padding: '0.15rem 0.45rem',
                          background: proposedMeta.confidence >= 80 ? 'rgba(16, 185, 129, 0.16)' : 'rgba(245, 158, 11, 0.16)',
                          color: proposedMeta.confidence >= 80 ? 'var(--accent-success)' : '#f59e0b',
                          border: '1px solid currentColor',
                          fontWeight: 600,
                        }}
                      >
                        {Math.round(proposedMeta.confidence)}% match
                      </span>
                    )}
                    <span className="text-xxs text-muted flex items-center mr-1">Sources:</span>
                    {proposedMeta.sources_used.map((src, i) => (
                      <span key={i} className="badge badge-identified" style={{ fontSize: '0.65rem', padding: '0.15rem 0.4rem' }}>
                        ✓ {src}
                      </span>
                    ))}
                    {proposedMeta.official_url && (
                      <a
                        href={proposedMeta.official_url}
                        target="_blank"
                        rel="noopener noreferrer"
                        className="text-xxs flex items-center gap-1"
                        style={{ color: 'var(--accent-cyan)', marginLeft: '0.25rem', textDecoration: 'underline' }}
                        title="Open matched official page"
                      >
                        <ExternalLink size={11} /> Official Page
                      </a>
                    )}
                  </div>
                )}
                {proposedMeta.match_reasons && proposedMeta.match_reasons.length > 0 ? (
                  <p className="text-xs text-secondary mb-3">
                    {proposedMeta.match_reasons.join(' · ')}
                  </p>
                ) : (
                  <p className="text-xs text-secondary mb-3">Harmonized across official metadata sources. Select which fields to apply.</p>
                )}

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
                      <input
                        type="checkbox"
                        checked={Boolean(diffSelections.cover_url)}
                        onChange={(e) => setDiffSelections(prev => ({ ...prev, cover_url: e.target.checked }))}
                      />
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
                    return (
                      <div key={field.key} className="diff-row" style={!hasChange ? { opacity: 0.5 } : {}}>
                        <label>{field.label}</label>
                        <span className="diff-value-old">{oldValStr || '<empty>'}</span>
                        <span className="diff-value-new">{newValStr || '<empty>'}</span>
                        <input
                          type="checkbox"
                          checked={Boolean(diffSelections[field.key])}
                          onChange={(e) => setDiffSelections(prev => ({ ...prev, [field.key]: e.target.checked }))}
                        />
                      </div>
                    );
                  })}
                  {(proposedMeta.lyrics || proposedMeta.synced_lyrics) && (
                    <div className="diff-row">
                      <label>Lyrics</label>
                      <span className="diff-value-old">{originalMeta?.lyrics || originalMeta?.synced_lyrics ? 'Lyrics present' : '<empty>'}</span>
                      <span className="diff-value-new">{proposedMeta.synced_lyrics ? 'Synced LRC found' : 'Plain Text found'}</span>
                      <input
                        type="checkbox"
                        checked={Boolean(diffSelections.lyrics)}
                        onChange={(e) => setDiffSelections(prev => ({ ...prev, lyrics: e.target.checked }))}
                      />
                    </div>
                  )}
                  <div className="diff-row" style={{ background: 'var(--color-accent-soft)', borderColor: 'var(--color-accent-border)' }}>
                    <label style={{ color: 'var(--accent-cyan)', fontWeight: 600 }}>Rename File</label>
                    <span className="diff-value-old" style={{ fontSize: '0.8rem' }}>{selectedFile?.file_name}</span>
                    <span className="diff-value-new" style={{ color: 'var(--accent-success)', fontWeight: 600, fontSize: '0.8rem' }}>
                      {(() => {
                        const ext = selectedFile?.format?.toLowerCase() || 'mp3';
                        const effectiveArtist = diffSelections.artist ? proposedMeta.artist : (originalMeta?.artist || proposedMeta.artist || '');
                        const effectiveTitle = diffSelections.title ? proposedMeta.title : (originalMeta?.title || proposedMeta.title || '');
                        const cleanArtist = toCleanEnglishFilename(effectiveArtist);
                        const cleanTitle = toCleanEnglishFilename(effectiveTitle);
                        if (cleanArtist && cleanTitle) {
                          return `${cleanArtist} - ${cleanTitle}.${ext}`;
                        }
                        return cleanTitle ? `${cleanTitle}.${ext}` : selectedFile?.file_name;
                      })()}
                    </span>
                    <input
                      type="checkbox"
                      checked={Boolean(diffSelections.rename_file)}
                      onChange={(e) => setDiffSelections(prev => ({ ...prev, rename_file: e.target.checked }))}
                    />
                  </div>
                </div>

                <div className="modal-actions" style={{ marginTop: '1rem', flexShrink: 0, flexWrap: 'wrap' }}>
                  <button
                    className="btn-danger"
                    onClick={() => {
                      const fp = selectedFile?.file_path;
                      discardSavedMatch(fp);
                      openNextSavedMatch(fp);
                    }}
                    title="Discard this saved match"
                  >
                    Discard Match
                  </button>
                  <button
                    className="btn-secondary"
                    onClick={() => { setShowDiffModal(false); setProposedMeta(null); }}
                    title="Close panel but keep this match saved for later"
                  >
                    Keep for Later
                  </button>
                  {Object.keys(batchMatches).filter(p => p !== selectedFile?.file_path).length > 0 && (
                    <button
                      className="btn-secondary"
                      onClick={() => openNextSavedMatch(selectedFile?.file_path)}
                      title="Jump to the next saved match"
                    >
                      Next ({Object.keys(batchMatches).filter(p => p !== selectedFile?.file_path).length})
                    </button>
                  )}
                  <button
                    className="btn-primary"
                    disabled={isSaving}
                    onClick={() => {
                      const mergedMeta = { ...proposedMeta };
                      ['title','artist','album','album_artist','year','genre','track_number','disc_number','bpm','key'].forEach(k => {
                        if (!diffSelections[k]) mergedMeta[k] = originalMeta?.[k] || '';
                      });
                      if (!diffSelections.lyrics) {
                        mergedMeta.lyrics = originalMeta?.lyrics || '';
                        mergedMeta.synced_lyrics = originalMeta?.synced_lyrics || '';
                      }
                      const coverUrlToSave = diffSelections.cover_url ? (proposedMeta.cover_url || null) : null;
                      if (!diffSelections.cover_url) {
                        mergedMeta.cover_url = '';
                      }
                      const doRename = Boolean(diffSelections.rename_file);
                      const targetPattern = organizeEnabled
                        ? (organizePattern || "{artist}/{album} ({year})/{track_number:02d} - {title}")
                        : "{artist} - {title}";
                      saveTags(mergedMeta, coverUrlToSave, doRename, targetPattern);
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
                  {(editedMeta?.cover_url || (!detailCoverError && selectedFile?.file_path)) ? (
                    <img
                      className="cover-img"
                      src={
                        editedMeta?.cover_url ||
                        `${API_BASE}/cover?path=${encodeURIComponent(selectedFile.file_path)}&t=${detailCoverTick}`
                      }
                      alt={editedMeta?.title || selectedFile.file_name}
                      onError={() => setDetailCoverError(true)}
                    />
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
                              openDiffPanel(selectedFile, { ...editedMeta }, autoCheckResult);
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

                {/* Lyrics Finder & Sync Studio Section */}
                <div className="mb-4">
                  <div className="flex items-center justify-between gap-2 flex-wrap mb-2">
                    <div className="lyrics-tabs" style={{ marginBottom: 0 }}>
                      <button 
                        type="button"
                        className={`lyrics-tab-btn ${lyricsTab === 'plain' ? 'active' : ''}`}
                        onClick={() => setLyricsTab('plain')}
                      >
                        Plain Lyrics
                      </button>
                      <button 
                        type="button"
                        className={`lyrics-tab-btn ${lyricsTab === 'synced' ? 'active' : ''}`}
                        onClick={() => setLyricsTab('synced')}
                      >
                        Synced (LRC)
                      </button>
                      <button
                        type="button"
                        className={`lyrics-tab-btn ${lyricsTab === 'studio' ? 'active' : ''}`}
                        onClick={openSyncStudioTab}
                        title="Listen to the track and tap to sync plain lyrics line by line"
                      >
                        Sync Studio
                      </button>
                    </div>
                    <button
                      type="button"
                      className="btn-secondary text-xs flex items-center gap-1"
                      style={{ padding: '0.3rem 0.65rem' }}
                      disabled={isSearchingLyrics}
                      onClick={() => handleFindLyrics(lyricsSearchQuery)}
                      title="Search LRCLIB & Lyrics.ovh matched by this song's exact duration"
                    >
                      {isSearchingLyrics ? <RefreshCw size={12} className="animate-spin" /> : <Search size={12} />}
                      {isSearchingLyrics ? 'Searching...' : 'Find Lyrics'}
                    </button>
                  </div>

                  {/* Optional custom lyrics query bar */}
                  <div className="flex gap-2 mb-2">
                    <input
                      type="text"
                      className="detail-input text-xs flex-1"
                      placeholder="Optional custom lyrics search (leave empty to use Artist + Title)"
                      value={lyricsSearchQuery}
                      onChange={(e) => setLyricsSearchQuery(e.target.value)}
                      onKeyDown={(e) => {
                        if (e.key === 'Enter') {
                          e.preventDefault();
                          handleFindLyrics(lyricsSearchQuery);
                        }
                      }}
                    />
                  </div>

                  {/* Duration-ranked lyrics candidate picker */}
                  {lyricsCandidates.length > 0 && (
                    <div className="lyrics-candidates-box mb-3">
                      <div className="flex items-center justify-between mb-1">
                        <span className="text-xxs font-semibold text-primary">
                          Select a Lyrics Match ({lyricsCandidates.length} found)
                        </span>
                        <button
                          type="button"
                          className="btn-xs"
                          onClick={() => setLyricsCandidates([])}
                          title="Close lyrics results"
                        >
                          <X size={11} />
                        </button>
                      </div>
                      <div className="flex flex-col gap-1" style={{ maxHeight: '175px', overflowY: 'auto' }}>
                        {lyricsCandidates.map((cand) => (
                          <div key={cand.id} className="lyrics-candidate-row">
                            <div className="min-w-0 flex-1">
                              <div className="flex items-center gap-1 flex-wrap">
                                <span className={`badge ${cand.has_synced ? 'badge-lyrics' : 'badge-no-lyrics'}`} style={{ fontSize: '0.62rem', padding: '0.1rem 0.35rem' }}>
                                  {cand.has_synced ? 'Synced LRC' : 'Plain'}
                                </span>
                                <span className="text-xs font-semibold truncate">{cand.title || 'Unknown'}</span>
                                <span className="text-xxs text-muted truncate">— {cand.artist}</span>
                              </div>
                              <div className="text-xxs text-muted flex items-center gap-2 flex-wrap mt-0.5">
                                <span>{cand.source}</span>
                                {cand.album && <span className="truncate" style={{ maxWidth: '150px' }}>{cand.album}</span>}
                                {cand.duration && (
                                  <span className="font-mono">
                                    {formatTime(cand.duration)}
                                    {cand.duration_diff !== null && cand.duration_diff !== undefined && (
                                      <span style={{ color: cand.duration_diff <= 2 ? 'var(--accent-success)' : cand.duration_diff <= 6 ? '#f59e0b' : 'var(--accent-error)' }}>
                                        {' '}(±{cand.duration_diff}s)
                                      </span>
                                    )}
                                  </span>
                                )}
                                <span>{cand.line_count} lines</span>
                              </div>
                            </div>
                            <button
                              type="button"
                              className="btn-primary text-xs"
                              style={{ padding: '0.25rem 0.6rem', flexShrink: 0 }}
                              onClick={() => applyLyricsCandidate(cand)}
                            >
                              <Check size={11} /> Use
                            </button>
                          </div>
                        ))}
                      </div>
                    </div>
                  )}

                  {lyricsTab === 'plain' && (
                    <textarea 
                      className="textarea-lyrics"
                      placeholder="Paste plain lyrics text here or click Find Lyrics..."
                      value={editedMeta?.lyrics || ''}
                      onChange={(e) => handleFieldChange('lyrics', e.target.value)}
                    />
                  )}

                  {lyricsTab === 'synced' && (
                    <div>
                      {/* Synced LRC Toolbar: Timestamp Offset Shifter + Copy to Plain + Export .lrc */}
                      <div className="lyrics-toolbar mb-2">
                        <div className="flex items-center gap-1 flex-wrap">
                          <span className="text-xxs text-muted mr-1">Shift timing:</span>
                          <button type="button" className="btn-xs font-mono" onClick={() => shiftLrcLocally(-500)} title="Make lyrics appear 0.5s earlier">-0.5s</button>
                          <button type="button" className="btn-xs font-mono" onClick={() => shiftLrcLocally(-100)} title="Make lyrics appear 0.1s earlier">-0.1s</button>
                          <button type="button" className="btn-xs font-mono" onClick={() => shiftLrcLocally(100)} title="Make lyrics appear 0.1s later">+0.1s</button>
                          <button type="button" className="btn-xs font-mono" onClick={() => shiftLrcLocally(500)} title="Make lyrics appear 0.5s later">+0.5s</button>
                        </div>
                        <div className="flex items-center gap-1">
                          <button
                            type="button"
                            className="btn-xs"
                            disabled={!editedMeta?.synced_lyrics?.trim()}
                            onClick={copySyncedToPlain}
                            title="Copy timestamp-stripped text into Plain Lyrics"
                          >
                            <FileText size={11} /> To Plain
                          </button>
                          <button
                            type="button"
                            className="btn-xs"
                            disabled={isExportingLrc || !editedMeta?.synced_lyrics?.trim()}
                            onClick={handleExportLrcFile}
                            title="Save a .lrc sidecar file next to this song (supported by Musicolet & mobile players)"
                          >
                            <Download size={11} /> {isExportingLrc ? 'Saving...' : 'Export .lrc'}
                          </button>
                        </div>
                      </div>

                      <textarea 
                        className="textarea-lyrics font-mono"
                        placeholder="[00:12.34]Synced lyric lines..."
                        value={editedMeta?.synced_lyrics || ''}
                        onChange={(e) => handleFieldChange('synced_lyrics', e.target.value)}
                      />

                      {/* Live Interactive Synced Preview (highlights current line while playing; click any line to seek) */}
                      {editedMeta?.synced_lyrics && (() => {
                        const parsed = parseLrcText(editedMeta.synced_lyrics);
                        if (parsed.length === 0) return null;
                        const isThisPlaying = playingFile?.file_path === selectedFile?.file_path;
                        let activeIdx = -1;
                        if (isThisPlaying) {
                          for (let i = 0; i < parsed.length; i++) {
                            if (audioCurrentTime + 0.15 >= parsed[i].seconds) {
                              activeIdx = i;
                            } else {
                              break;
                            }
                          }
                        }
                        return (
                          <div className="synced-lyrics-list mt-2">
                            {parsed.map((line, idx) => (
                              <button
                                key={idx}
                                type="button"
                                className={`synced-line synced-line-btn ${idx === activeIdx ? 'active' : ''}`}
                                onClick={() => seekToLyricLine(line.seconds)}
                                title="Click to jump playback to this line"
                              >
                                <span className="synced-time">{line.time}</span>
                                <span className="synced-text">{line.text || '♪'}</span>
                              </button>
                            ))}
                          </div>
                        );
                      })()}
                    </div>
                  )}

                  {lyricsTab === 'studio' && (
                    <div
                      className="sync-studio-panel"
                      tabIndex={0}
                      onKeyDown={(e) => {
                        if (e.code === 'Space' || e.code === 'Enter') {
                          e.preventDefault();
                          stampCurrentStudioLine();
                        }
                      }}
                    >
                      <div className="flex items-center justify-between gap-2 flex-wrap mb-2">
                        <div className="flex items-center gap-2">
                          <button
                            type="button"
                            className="btn-secondary text-xs flex items-center gap-1"
                            style={{ padding: '0.3rem 0.65rem' }}
                            onClick={() => {
                              if (playingFile?.file_path === selectedFile?.file_path) {
                                togglePlayPause();
                              } else if (selectedFile) {
                                playTrack(selectedFile);
                              }
                            }}
                          >
                            {playingFile?.file_path === selectedFile?.file_path && isPlaying ? <Pause size={12} /> : <Play size={12} />}
                            {playingFile?.file_path === selectedFile?.file_path && isPlaying ? 'Pause' : 'Play Track'}
                          </button>
                          <span className="text-xs font-mono text-muted">
                            {playingFile?.file_path === selectedFile?.file_path ? formatLrcTimestamp(audioCurrentTime) : '[00:00.00]'}
                          </span>
                        </div>
                        <div className="flex items-center gap-1">
                          <button type="button" className="btn-xs" onClick={initSyncStudioFromPlain} title="Reload lines from Plain Lyrics">
                            Reload Lines
                          </button>
                          <button type="button" className="btn-xs" disabled={syncStudioIndex <= 0} onClick={undoStudioStamp}>
                            Undo
                          </button>
                          <button
                            type="button"
                            className="btn-primary text-xs"
                            style={{ padding: '0.28rem 0.65rem' }}
                            disabled={Object.keys(syncStudioTimestamps).length === 0}
                            onClick={applySyncStudioToLrc}
                          >
                            <CheckCircle2 size={12} /> Apply LRC
                          </button>
                        </div>
                      </div>

                      {syncStudioLines.length === 0 ? (
                        <p className="text-xs text-muted">
                          Add lyrics in the <strong>Plain Lyrics</strong> tab (or click <strong>Find Lyrics</strong>), then click <strong>Reload Lines</strong> to tap-sync them to the music.
                        </p>
                      ) : (
                        <>
                          <div className="flex items-center gap-2 mb-2">
                            <button
                              type="button"
                              className="btn-primary flex-1 text-xs"
                              style={{ padding: '0.5rem 0.75rem' }}
                              disabled={syncStudioIndex >= syncStudioLines.length}
                              onClick={stampCurrentStudioLine}
                            >
                              {syncStudioIndex >= syncStudioLines.length
                                ? 'All lines stamped! Click Apply LRC above.'
                                : `Stamp Line ${syncStudioIndex + 1} / ${syncStudioLines.length} (Space / Click)`}
                            </button>
                          </div>
                          <div className="synced-lyrics-list">
                            {syncStudioLines.map((line, idx) => {
                              const stamped = syncStudioTimestamps[idx];
                              const isCurrent = idx === syncStudioIndex;
                              return (
                                <div
                                  key={idx}
                                  className={`synced-line ${isCurrent ? 'studio-current' : ''} ${stamped !== undefined ? 'studio-done' : ''}`}
                                  style={{ cursor: 'pointer', padding: '0.2rem 0.4rem', borderRadius: '4px' }}
                                  onClick={() => setSyncStudioIndex(idx)}
                                >
                                  <span className="synced-time">
                                    {stamped !== undefined ? formatLrcTimestamp(stamped) : isCurrent ? '▶ NEXT' : '--:--.--'}
                                  </span>
                                  <span className="synced-text">{line}</span>
                                </div>
                              );
                            })}
                          </div>
                        </>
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
                      <div className="flex gap-2">
                        <input 
                          type="text" 
                          className="detail-input text-xs flex-1" 
                          placeholder="e.g. D:\OrganizedMusic"
                          value={customOutDir}
                          onChange={(e) => setCustomOutDir(e.target.value)}
                        />
                        <button
                          type="button"
                          className="btn-secondary text-xs flex items-center gap-1"
                          disabled={isBrowsingFolder}
                          onClick={() => browseForFolder(customOutDir || scanPath, 'Select Output Base Directory', (chosen) => setCustomOutDir(chosen))}
                        >
                          <FolderOpen size={12} /> Browse
                        </button>
                      </div>
                    </div>
                  )}
                </div>

                {/* Check & Fix Checkboxes + Resolver Mode Switcher */}
                <div className="flex items-center justify-between gap-2 flex-wrap mb-2">
                  <div className="fix-options-row" role="group" aria-label="What to check and fix">
                    <span className="text-xxs text-muted font-semibold">Check & Fix:</span>
                    <label className="fix-option-checkbox">
                      <input type="checkbox" checked={allFixSelected} onChange={() => toggleFixOption('all')} />
                      <span>All</span>
                    </label>
                    <label className="fix-option-checkbox">
                      <input type="checkbox" checked={fixOptions.metadata} onChange={() => toggleFixOption('metadata')} />
                      <span>Metadata</span>
                    </label>
                    <label className="fix-option-checkbox">
                      <input type="checkbox" checked={fixOptions.cover} onChange={() => toggleFixOption('cover')} />
                      <span>Cover Photo</span>
                    </label>
                    <label className="fix-option-checkbox">
                      <input type="checkbox" checked={fixOptions.lyrics} onChange={() => toggleFixOption('lyrics')} />
                      <span>Lyrics</span>
                    </label>
                  </div>
                  <div className="downloader-mode-toggle" role="group" aria-label="Metadata resolver mode">
                    <button
                      type="button"
                      className={`downloader-mode-btn ${resolverMode === 'official' ? 'active' : ''}`}
                      style={{ padding: '0.2rem 0.55rem', fontSize: '0.7rem' }}
                      onClick={() => handleResolverModeChange('official')}
                      title="Search official music websites (Apple Music, Deezer, MusicBrainz, LRCLIB + Persian catalog fallback)"
                    >
                      Official Sites
                    </button>
                    <button
                      type="button"
                      className={`downloader-mode-btn ${resolverMode === 'pipeline' ? 'active' : ''}`}
                      style={{ padding: '0.2rem 0.55rem', fontSize: '0.7rem' }}
                      onClick={() => handleResolverModeChange('pipeline')}
                      title="Use the legacy multi-API & Gemini pipeline configured in Settings"
                    >
                      API Pipeline
                    </button>
                  </div>
                </div>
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
                    onClick={() => autoIdentify(selectedFile, manualSearchQuery, { openWhenDone: true })}
                  >
                    <Search size={12} /> Search
                  </button>
                  <button
                    className="btn-secondary text-xs flex items-center gap-1"
                    disabled={isIdentifying}
                    onClick={() => geminiIdentify(selectedFile)}
                    title="Ask Gemini AI directly to identify this track from its filename and tags"
                  >
                    <Sparkles size={12} /> Gemini AI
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
          }
          </div>

          {hasVisitedPlayer && (
            <div style={{ display: activeTab === 'player' ? 'flex' : 'none', flex: 1, minHeight: 0, width: '100%' }}>
              <MusicPlayerView
                apiBase={API_BASE}
                defaultSourceDir={defaultPlayerDir}
                playingFile={playingFile}
                isPlaying={isPlaying}
                audioCurrentTime={audioCurrentTime}
                onPlayTrack={playFromPlayerQueue}
                onTogglePlayPause={togglePlayPause}
                onSeek={commitSeek}
                playerShuffle={playerShuffle}
                onToggleShuffle={() => setPlayerShuffle(prev => !prev)}
                playerRepeat={playerRepeat}
                onCycleRepeat={() => setPlayerRepeat(prev => (prev === 'off' ? 'all' : prev === 'all' ? 'one' : 'off'))}
                browseForFolder={browseForFolder}
                showStatus={showStatus}
                formatTime={formatTime}
                parseLrcText={parseLrcText}
                onSearchArtistOnline={searchArtistOnline}
                onStopPlayback={stopAudioPlayer}
                onTrackUpdated={syncPlayingFileMetadata}
                jumpToPlayingSignal={jumpToPlayingSignal}
              />
            </div>
          )}

          <div className="downloader-panel" style={{ display: activeTab === 'downloader' ? undefined : 'none' }}>
              <div className="details-header" style={{ marginBottom: '0.25rem' }}>
                <span className="flex items-center gap-2">
                  <Download size={18} /> Music Downloader
                </span>
              </div>

              {/* Search Mode + Search Bar */}
              <form className="downloader-search-row" onSubmit={handleScraperSearch}>
                <div className="downloader-mode-toggle" role="group" aria-label="Search by">
                  <button
                    type="button"
                    className={`downloader-mode-btn ${downloaderSearchMode === 'artist' ? 'active' : ''}`}
                    onClick={() => setDownloaderSearchMode('artist')}
                  >
                    Singer
                  </button>
                  <button
                    type="button"
                    className={`downloader-mode-btn ${downloaderSearchMode === 'title' ? 'active' : ''}`}
                    onClick={() => setDownloaderSearchMode('title')}
                  >
                    Song Title
                  </button>
                  <button
                    type="button"
                    className={`downloader-mode-btn ${downloaderSearchMode === 'all' ? 'active' : ''}`}
                    onClick={() => setDownloaderSearchMode('all')}
                  >
                    Both
                  </button>
                </div>
                <input
                  type="text"
                  className="detail-input flex-1"
                  value={downloaderQuery}
                  onChange={(e) => setDownloaderQuery(e.target.value)}
                />
                <button
                  type="submit"
                  className="btn-primary"
                  disabled={isSearchingScraper}
                >
                  {isSearchingScraper ? <RefreshCw className="animate-spin" size={15} /> : <Search size={15} />}
                  {isSearchingScraper ? 'Searching...' : 'Search'}
                </button>
              </form>

              {/* Target Folder, Library Duplicate Check & Options */}
              <div className="downloader-options-box">
                <div className="flex items-center gap-2">
                  <span className="text-xs font-semibold text-secondary flex-shrink-0" style={{ width: '74px' }}>Save to:</span>
                  <input
                    type="text"
                    className="detail-input text-xs flex-1"
                    placeholder="e.g. C:\Music\Downloads"
                    value={downloadOutputDir}
                    onChange={(e) => setDownloadOutputDir(e.target.value)}
                  />
                  <button
                    type="button"
                    className="btn-xs flex-shrink-0"
                    disabled={isBrowsingFolder}
                    onClick={() =>
                      browseForFolder(downloadOutputDir || scanPath, 'Select Download Folder', (chosen) => {
                        setDownloadOutputDir(chosen);
                      })
                    }
                  >
                    <FolderOpen size={12} /> Browse
                  </button>
                </div>

                {checkLibraryExists && (
                  <div className="flex items-center gap-2">
                    <span className="text-xs font-semibold text-secondary flex-shrink-0" style={{ width: '74px' }}>Library dir:</span>
                    <input
                      type="text"
                      className="detail-input text-xs flex-1"
                      placeholder="e.g. C:\Music\Library (scans subfolders + ID3 tags)"
                      value={libraryCheckDir}
                      onChange={(e) => setLibraryCheckDir(e.target.value)}
                    />
                    <button
                      type="button"
                      className="btn-xs flex-shrink-0"
                      disabled={isBrowsingFolder}
                      onClick={() =>
                        browseForFolder(libraryCheckDir || scanPath, 'Select Music Library Directory to Check', (chosen) => {
                          setLibraryCheckDir(chosen);
                        })
                      }
                    >
                      <FolderOpen size={12} /> Browse
                    </button>
                  </div>
                )}

                <div className="flex items-center gap-4 flex-wrap text-xs text-secondary">
                  <label className="flex items-center gap-1.5 cursor-pointer" title="Scan your music library directory (including subfolders & ID3 tags) and tag matching search results as Already Exists">
                    <input
                      type="checkbox"
                      checked={checkLibraryExists}
                      onChange={(e) => setCheckLibraryExists(e.target.checked)}
                    />
                    Check music directory for existing songs
                  </label>
                  <label className="flex items-center gap-1.5 cursor-pointer">
                    <input
                      type="checkbox"
                      checked={hideAlreadyExisting}
                      onChange={(e) => setHideAlreadyExisting(e.target.checked)}
                    />
                    Hide already existing
                  </label>
                  <label className="flex items-center gap-1.5 cursor-pointer">
                    <input
                      type="checkbox"
                      checked={includeRemixes}
                      onChange={(e) => setIncludeRemixes(e.target.checked)}
                    />
                    Include Remixes
                  </label>
                  <label className="flex items-center gap-1.5 cursor-pointer" title="Use AI / Music APIs to fix typos, resolve exact artist & song names, and filter strictly to matching tracks">
                    <input
                      type="checkbox"
                      checked={useSmartSearch}
                      onChange={(e) => setUseSmartSearch(e.target.checked)}
                    />
                    Smart API search (fix typos &amp; exact results)
                  </label>
                  <label className="flex items-center gap-1.5 cursor-pointer">
                    <input
                      type="checkbox"
                      checked={cleanDownloadedTags}
                      onChange={(e) => setCleanDownloadedTags(e.target.checked)}
                    />
                    Auto-clean site tags
                  </label>
                </div>
              </div>

              {downloaderError && (
                <div className="text-xs text-error" style={{ padding: '0.5rem 0.75rem', background: 'rgba(244,63,94,0.1)', borderRadius: '6px', border: '1px solid rgba(244,63,94,0.3)' }}>
                  {downloaderError}
                </div>
              )}

              {/* Results Header */}
              {downloaderTotal !== null && !isSearchingScraper && (
                <div className="flex items-center justify-between text-xs text-secondary">
                  <span className="flex items-center gap-2 flex-wrap">
                    <span>
                      <strong className="text-primary">{downloaderNewCount}</strong> new song(s) not in your library
                      {downloaderExistingCount > 0 && !hideAlreadyExisting && (
                        <span className="ml-2 text-warning">· {downloaderExistingCount} already exist</span>
                      )}
                    </span>
                    {resolvedArtistInfo && resolvedArtistInfo.canonical_name && resolvedArtistInfo.source !== 'raw' && (
                      <span className="summary-chip" title={`Verified via ${resolvedArtistInfo.source}`}>
                        Artist: {resolvedArtistInfo.canonical_name}
                        {resolvedArtistInfo.persian_name && resolvedArtistInfo.persian_name !== resolvedArtistInfo.canonical_name
                          ? ` (${resolvedArtistInfo.persian_name})`
                          : ''}
                      </span>
                    )}
                    {smartSearchInfo && smartSearchInfo.corrected_query && (
                      <span className="summary-chip" title={`Smart Search via ${smartSearchInfo.source}`}>
                        <Sparkles size={11} style={{ marginRight: 4 }} />
                        Smart: {smartSearchInfo.corrected_query}
                      </span>
                    )}
                  </span>
                </div>
              )}

              {/* Results List */}
              <div className="downloader-results-list">
                {isSearchingScraper && (
                  <div className="text-center p-6 text-secondary text-sm flex flex-col items-center gap-2">
                    <RefreshCw className="animate-spin" size={24} />
                    <span>Searching for matching songs & direct high-quality MP3 links...</span>
                  </div>
                )}

                {!isSearchingScraper && downloaderResults.length === 0 && downloaderTotal === null && (
                  <div className="text-center p-6 text-muted text-sm flex flex-col items-center gap-2">
                    <Globe size={36} style={{ opacity: 0.45 }} />
                    <p>Search any Persian artist or track name to scrape songs and download directly in 320 kbps MP3.</p>
                  </div>
                )}

                {!isSearchingScraper && downloaderResults.length === 0 && downloaderTotal === 0 && (
                  <div className="text-center p-6 text-muted text-sm">
                    No downloadable MP3 tracks matched your query. Try Persian or English spelling.
                  </div>
                )}

                {!isSearchingScraper && downloaderResults
                  .filter(track => !hideAlreadyExisting || !(track.already_exists || track.already_downloaded))
                  .map((track) => {
                  const dlState = downloadStates[track.id];
                  const isDownloading = dlState?.status === 'downloading';
                  const isDone = dlState?.status === 'done';
                  const existsLocally = Boolean(track.already_exists || track.already_downloaded);
                  const isPreviewing = playingFile?.is_remote_stream && playingFile?.id === track.id && isPlaying;

                  return (
                    <div key={track.id} className={`downloader-track-card ${existsLocally && !isDone ? 'already-exists' : ''}`}>
                      <div className="downloader-track-cover">
                        {track.cover_url ? (
                          <img src={track.cover_url} alt={track.title} loading="lazy" />
                        ) : (
                          <Music size={20} className="text-muted" />
                        )}
                      </div>

                      <div className="downloader-track-info">
                        <div className="downloader-track-title" title={track.title}>
                          {track.title}
                        </div>
                        <div className="downloader-track-artist" title={track.artist}>
                          {track.artist}
                          {track.persian_title && track.persian_title !== track.title && (
                            <span className="downloader-persian-sub"> · {track.persian_title}</span>
                          )}
                        </div>
                        <div className="downloader-track-meta">
                          <span className="badge badge-identified" style={{ fontSize: '0.62rem', padding: '0.08rem 0.4rem' }}>
                            {track.best_quality || '320'} kbps
                          </span>
                          {track.is_remix && (
                            <span className="badge badge-lyrics" style={{ fontSize: '0.62rem', padding: '0.08rem 0.4rem' }}>
                              Remix
                            </span>
                          )}
                          {track.from_collection && (
                            <span className="summary-chip" style={{ fontSize: '0.62rem', padding: '0.08rem 0.4rem' }} title={track.from_collection}>
                              Playlist
                            </span>
                          )}
                          {track.date && (
                            <span className="text-xxs text-muted">{track.date}</span>
                          )}
                          {existsLocally && !isDone && (
                            <span
                              className="downloader-exists-badge"
                              title={track.existing_path ? `Found at: ${track.existing_path}` : 'Already exists in your music directory'}
                            >
                              ✓ Already Exists
                            </span>
                          )}
                          {isDone && (
                            <span className="text-xxs text-success">
                              ✓ Saved ({dlState.bitrate}k · {dlState.sizeMb} MB)
                            </span>
                          )}
                          {dlState?.status === 'error' && (
                            <span className="text-xxs text-error">{dlState.error}</span>
                          )}
                        </div>
                      </div>

                      <div className="downloader-track-actions">
                        <button
                          type="button"
                          className={`btn-xs ${isPreviewing ? 'active-preview' : ''}`}
                          onClick={() => playDownloaderTrack(track)}
                          title={isPreviewing ? 'Pause' : 'Play in app'}
                        >
                          {isPreviewing ? <Pause size={12} /> : <Play size={12} />}
                        </button>

                        {track.page_url && (
                          <a
                            href={track.page_url}
                            target="_blank"
                            rel="noreferrer"
                            className="btn-xs"
                            title="Open source page"
                          >
                            <ExternalLink size={12} />
                          </a>
                        )}

                        <button
                          type="button"
                          className={`btn-primary downloader-dl-btn ${isDone ? 'done' : ''}`}
                          disabled={isDownloading}
                          onClick={() => handleDownloadScrapedTrack(track)}
                        >
                          {isDownloading ? (
                            <RefreshCw className="animate-spin" size={13} />
                          ) : isDone ? (
                            <Check size={13} />
                          ) : (
                            <Download size={13} />
                          )}
                          {isDownloading ? 'Saving...' : isDone ? 'Saved' : 'Download'}
                        </button>
                      </div>
                    </div>
                  );
                })}
              </div>
          </div>

          <div className="transcoder-grid" style={{ display: activeTab === 'transcoder' ? undefined : 'none' }}>
              <div className="details-header">Audio Transcoder</div>

              {/* Target Formats */}
              <div className="transcoder-controls">
                <div className="meta-field">
                  <label>Target Format (Always Highest Quality)</label>
                  <select 
                    className="detail-input"
                    value={targetFormat}
                    onChange={(e) => setTargetFormat(e.target.value)}
                  >
                    <option value="mp3">MP3 (320 kbps Highest)</option>
                    <option value="m4a">M4A (AAC 320 kbps Highest)</option>
                    <option value="flac">FLAC (Lossless)</option>
                    <option value="wav">WAV (PCM - Uncompressed)</option>
                    <option value="ogg">OGG (Vorbis Highest)</option>
                  </select>
                </div>
              </div>

              <div className="flex items-center gap-5 flex-wrap">
                <label className="text-sm flex items-center gap-2 cursor-pointer">
                  <input 
                    type="checkbox" 
                    checked={nonMp3Only}
                    onChange={(e) => handleToggleNonMp3Only(e.target.checked)}
                  />
                  Only show &amp; select non-MP3 files ({files.filter(isNonMp3File).length})
                </label>

                <label className="text-sm flex items-center gap-2 cursor-pointer">
                  <input 
                    type="checkbox" 
                    checked={deleteSource}
                    onChange={(e) => setDeleteSource(e.target.checked)}
                  />
                  Delete original file after successful conversion
                </label>
              </div>

              {/* Scanned files checklist */}
              <div>
                <div className="flex items-center justify-between gap-2 mb-2">
                  <label className="text-xs font-semibold text-secondary">
                    SELECT FILES TO CONVERT{nonMp3Only ? ' (NON-MP3 ONLY)' : ''}:
                  </label>
                  <label className="text-xs flex items-center gap-2 cursor-pointer text-primary">
                    <input
                      type="checkbox"
                      disabled={transcoderVisibleFiles.length === 0}
                      checked={
                        transcoderVisibleFiles.length > 0 &&
                        transcoderVisibleFiles.every(f => selectedTranscodeFiles.includes(f.file_path))
                      }
                      onChange={handleToggleTranscodeSelectAll}
                    />
                    <span>Select All ({selectedTranscodeFiles.length}/{transcoderVisibleFiles.length})</span>
                  </label>
                </div>
                <div className="transcoder-file-list">
                  {transcoderVisibleFiles.length === 0 ? (
                    <div className="text-xs text-muted p-3 text-center">
                      {nonMp3Only ? 'All scanned files are already MP3!' : 'Scan a folder in the Organizer tab first.'}
                    </div>
                  ) : transcoderVisibleFiles.map(file => (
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
                  className={`settings-subtab ${settingsSubTab === 'appearance' ? 'active' : ''}`}
                  onClick={() => setSettingsSubTab('appearance')}
                >
                  <Palette size={14} /> Appearance
                </button>
                <button
                  className={`settings-subtab ${settingsSubTab === 'sources' ? 'active' : ''}`}
                  onClick={() => setSettingsSubTab('sources')}
                >
                  <Globe size={14} /> Download Sources
                </button>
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

              {/* ── SUB-TAB 0: APPEARANCE & THEMES ── */}
              {settingsSubTab === 'appearance' && (
                <div className="flex flex-col gap-4">
                  <div className="settings-card">
                    <div className="flex items-center justify-between gap-2">
                      <span className="settings-card-title">Color Theme & Gradient</span>
                      <span className="summary-chip">Saved automatically</span>
                    </div>
                    <p className="text-xs text-secondary">
                      Choose the backdrop gradient and accent palette used across the liquid-glass interface.
                    </p>
                    <div className="theme-grid">
                      {APP_THEMES.map((t) => {
                        const isSelected = appTheme === t.id;
                        return (
                          <button
                            key={t.id}
                            type="button"
                            className={`theme-card ${isSelected ? 'active' : ''}`}
                            onClick={() => setAppTheme(t.id)}
                          >
                            <div className={`theme-swatch-preview ${t.swatchClass}`} />
                            <div className="flex items-center justify-between gap-2 w-full">
                              <span className="font-semibold text-sm text-primary">{t.name}</span>
                              {isSelected && (
                                <span className="badge badge-identified">Active</span>
                              )}
                            </div>
                            <span className="text-xs text-muted">{t.desc}</span>
                          </button>
                        );
                      })}
                    </div>
                  </div>
                </div>
              )}

              {/* ── SUB-TAB 0.5: DOWNLOAD SOURCES ── */}
              {settingsSubTab === 'sources' && (() => {
                const activeSites = scraperProviders.filter(p => p.status === 'active');
                const plannedSites = scraperProviders.filter(p => p.status !== 'active');
                return (
                  <div className="flex flex-col gap-4">
                    <div className="settings-summary-bar">
                      <div className="flex items-center gap-2 flex-wrap">
                        <span className="provider-status-pill ready">{activeSites.length} Active</span>
                        <span className="summary-chip">{plannedSites.length} Planned</span>
                      </div>
                      <span className="text-xs text-secondary">
                        Searches all active sites in parallel &amp; deduplicates matching songs
                      </span>
                    </div>

                    <div className="settings-card">
                      <div className="flex items-center justify-between gap-2">
                        <span className="settings-card-title">Active Download Websites</span>
                        <span className="text-xs text-muted">Direct web scraping · Highest bitrate</span>
                      </div>
                      <div className="flex flex-col gap-2">
                        {activeSites.map(site => (
                          <div key={site.id} className="pipeline-step-row">
                            <div className="flex flex-col min-w-0">
                              <span className="text-sm font-semibold text-primary">{site.domain}</span>
                              <span className="text-xs text-muted">{site.description}</span>
                            </div>
                            <div className="flex items-center gap-2 flex-shrink-0">
                              <span className="provider-status-pill ready">Active</span>
                              {site.base_url && (
                                <a
                                  href={site.base_url}
                                  target="_blank"
                                  rel="noreferrer"
                                  className="btn-xs"
                                  title={`Open ${site.domain}`}
                                >
                                  <ExternalLink size={12} />
                                </a>
                              )}
                            </div>
                          </div>
                        ))}
                      </div>
                    </div>

                    {plannedSites.length > 0 && (
                      <div className="settings-card">
                        <div className="flex items-center justify-between gap-2">
                          <span className="settings-card-title">Planned Websites (Future Reference)</span>
                          <span className="text-xs text-muted">Not scraped yet</span>
                        </div>
                        <div className="flex flex-col gap-2">
                          {plannedSites.map(site => (
                            <div key={site.id} className="pipeline-step-row">
                              <div className="flex flex-col min-w-0">
                                <span className="text-sm font-medium text-secondary">{site.domain}</span>
                                <span className="text-xs text-muted">{site.description}</span>
                              </div>
                              <span className="summary-chip">Planned</span>
                            </div>
                          ))}
                        </div>
                      </div>
                    )}
                  </div>
                );
              })()}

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
                    {/* API Keys Manager Card */}
                    <div className="settings-card">
                      <div className="flex items-center justify-between gap-2 flex-wrap">
                        <span className="settings-card-title flex items-center gap-2">
                          <KeyRound size={15} /> Your API Keys
                        </span>
                        <button
                          type="button"
                          className="btn-primary text-xs"
                          style={{ padding: '0.35rem 0.75rem' }}
                          onClick={handleSaveApiKeys}
                          disabled={isSavingApiKeys}
                        >
                          <Save size={12} /> {isSavingApiKeys ? 'Saving...' : 'Save API Keys'}
                        </button>
                      </div>
                      <p className="text-xs text-secondary">
                        Add or update your API keys here. Keys are stored locally in your private <code>.env</code> file and applied immediately.
                      </p>
                      <div className="flex flex-col gap-2.5">
                        {apiKeysList.map((item) => {
                          const isRevealed = Boolean(revealedApiKeys[item.env_var]);
                          const currentVal = apiKeyDrafts[item.env_var] ?? '';
                          return (
                            <div key={item.env_var} className="api-key-row">
                              <div className="flex items-center justify-between gap-2 mb-1">
                                <div className="flex items-center gap-2">
                                  <span className="text-xs font-semibold text-primary">{item.label}</span>
                                  <span className={`provider-status-pill ${item.configured ? 'ready' : 'missing_key'}`}>
                                    {item.configured ? 'Configured' : 'Not Set'}
                                  </span>
                                </div>
                                <span className="text-xxs font-mono text-muted">{item.env_var}</span>
                              </div>
                              <p className="text-xxs text-muted mb-1.5">{item.description}</p>
                              <div className="flex items-center gap-2">
                                <input
                                  type={isRevealed ? 'text' : 'password'}
                                  className="detail-input text-xs flex-1 font-mono"
                                  placeholder={`Enter ${item.env_var}...`}
                                  value={currentVal}
                                  onChange={(e) =>
                                    setApiKeyDrafts((prev) => ({
                                      ...prev,
                                      [item.env_var]: e.target.value,
                                    }))
                                  }
                                />
                                <button
                                  type="button"
                                  className="btn-xs"
                                  onClick={() =>
                                    setRevealedApiKeys((prev) => ({
                                      ...prev,
                                      [item.env_var]: !prev[item.env_var],
                                    }))
                                  }
                                  title={isRevealed ? 'Hide key' : 'Show key'}
                                >
                                  {isRevealed ? <EyeOff size={12} /> : <Eye size={12} />}
                                </button>
                              </div>
                            </div>
                          );
                        })}
                      </div>
                      {apiKeysEnvPath && (
                        <div className="text-xxs text-muted font-mono truncate" title={apiKeysEnvPath}>
                          Stored locally in: {apiKeysEnvPath}
                        </div>
                      )}
                    </div>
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
                  <div className="flex flex-col gap-4">
                    {/* Default Directories Card */}
                    <div className="settings-card">
                      <div className="flex items-center justify-between gap-2 flex-wrap">
                        <span className="settings-card-title flex items-center gap-2">
                          <FolderOpen size={15} /> Default Directories
                        </span>
                        <button
                          type="button"
                          className="btn-primary text-xs"
                          style={{ padding: '0.35rem 0.75rem' }}
                          onClick={handleSaveDefaultDirs}
                          disabled={isSavingDefaults}
                        >
                          <Save size={12} /> {isSavingDefaults ? 'Saving...' : 'Save Defaults'}
                        </button>
                      </div>
                      <p className="text-xs text-secondary">
                        Choose your default folders for the Organizer and Downloader tabs. Saved privately on this PC.
                      </p>

                      <div className="flex flex-col gap-3">
                        <div className="meta-field">
                          <label>Default Organizer Folder (leave empty to use the app&apos;s own folder)</label>
                          <div className="flex items-center gap-2">
                            <input
                              type="text"
                              className="detail-input text-xs flex-1"
                              placeholder="Auto (same folder as Aion-Track-Organizer.exe)"
                              value={defaultOrganizerDraft}
                              onChange={(e) => setDefaultOrganizerDraft(e.target.value)}
                            />
                            <button
                              type="button"
                              className="btn-xs flex-shrink-0"
                              disabled={isBrowsingFolder}
                              onClick={() =>
                                browseForFolder(defaultOrganizerDraft || scanPath, 'Select Default Organizer Folder', (chosen) => {
                                  if (chosen) setDefaultOrganizerDraft(chosen);
                                })
                              }
                            >
                              <FolderOpen size={12} /> Browse
                            </button>
                          </div>
                        </div>

                        <div className="meta-field">
                          <label>Default Music Player Folder (independent from Organizer)</label>
                          <div className="flex items-center gap-2">
                            <input
                              type="text"
                              className="detail-input text-xs flex-1"
                              placeholder="e.g. D:\MUSICS\Corrected"
                              value={defaultPlayerDraft}
                              onChange={(e) => setDefaultPlayerDraft(e.target.value)}
                            />
                            <button
                              type="button"
                              className="btn-xs flex-shrink-0"
                              disabled={isBrowsingFolder}
                              onClick={() =>
                                browseForFolder(defaultPlayerDraft || defaultLibraryDraft || '', 'Select Default Music Player Folder', (chosen) => {
                                  if (chosen) setDefaultPlayerDraft(chosen);
                                })
                              }
                            >
                              <FolderOpen size={12} /> Browse
                            </button>
                          </div>
                        </div>

                        <div className="meta-field">
                          <label>Default Downloader &quot;Save to&quot; Folder</label>
                          <div className="flex items-center gap-2">
                            <input
                              type="text"
                              className="detail-input text-xs flex-1"
                              placeholder="e.g. D:\MUSICS\New_To_Add"
                              value={defaultDownloadDraft}
                              onChange={(e) => setDefaultDownloadDraft(e.target.value)}
                            />
                            <button
                              type="button"
                              className="btn-xs flex-shrink-0"
                              disabled={isBrowsingFolder}
                              onClick={() =>
                                browseForFolder(defaultDownloadDraft || scanPath, 'Select Default Download Folder', (chosen) => {
                                  if (chosen) setDefaultDownloadDraft(chosen);
                                })
                              }
                            >
                              <FolderOpen size={12} /> Browse
                            </button>
                          </div>
                        </div>

                        <div className="meta-field">
                          <label>Default Music Library Folder (used to detect existing songs)</label>
                          <div className="flex items-center gap-2">
                            <input
                              type="text"
                              className="detail-input text-xs flex-1"
                              placeholder="e.g. D:\MUSICS"
                              value={defaultLibraryDraft}
                              onChange={(e) => setDefaultLibraryDraft(e.target.value)}
                            />
                            <button
                              type="button"
                              className="btn-xs flex-shrink-0"
                              disabled={isBrowsingFolder}
                              onClick={() =>
                                browseForFolder(defaultLibraryDraft || scanPath, 'Select Default Library Folder', (chosen) => {
                                  if (chosen) setDefaultLibraryDraft(chosen);
                                })
                              }
                            >
                              <FolderOpen size={12} /> Browse
                            </button>
                          </div>
                        </div>

                        {userDataDir && (
                          <div className="api-key-row flex items-center justify-between gap-3 flex-wrap">
                            <div className="min-w-0 flex-1">
                              <div className="text-xs font-semibold text-primary">
                                Persistent User Data Folder (survives updates &amp; reinstalls)
                              </div>
                              <div className="text-xxs font-mono text-muted truncate" title={userDataDir}>
                                {userDataDir}
                              </div>
                            </div>
                            <button
                              type="button"
                              className="btn-xs flex-shrink-0"
                              onClick={() => {
                                fetch(`${API_BASE}/user-data/open-folder`, { method: 'POST' }).catch(() => {});
                              }}
                            >
                              <FolderOpen size={12} /> Open Data Folder
                            </button>
                          </div>
                        )}
                      </div>
                    </div>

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
                        <div className="flex gap-2">
                          <input
                            type="text"
                            className="detail-input flex-1"
                            value={customOutDir}
                            onChange={(e) => setCustomOutDir(e.target.value)}
                            placeholder="Leave empty to keep files in their current folder"
                          />
                          <button
                            type="button"
                            className="btn-secondary text-xs flex items-center gap-1"
                            disabled={isBrowsingFolder}
                            onClick={() => browseForFolder(customOutDir || scanPath, 'Select Default Output Directory', (chosen) => setCustomOutDir(chosen))}
                          >
                            <FolderOpen size={14} /> Browse
                          </button>
                        </div>
                      </div>

                      <div className="test-result" style={{ marginTop: '0.25rem' }}>
                        <div className="text-xxs text-muted uppercase font-semibold mb-1">Live Path Preview</div>
                        <div className="text-xs font-mono" style={{ color: 'var(--accent-cyan)', wordBreak: 'break-all' }}>
                          {previewBase}{samplePattern}.mp3
                        </div>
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
        preload="metadata"
        onTimeUpdate={() => {
          if (audioRef.current && !isSeekingRef.current) {
            setAudioCurrentTime(audioRef.current.currentTime || 0);
          }
        }}
        onLoadedMetadata={() => {
          if (audioRef.current && Number.isFinite(audioRef.current.duration)) {
            setAudioDuration(audioRef.current.duration);
          }
        }}
        onDurationChange={() => {
          if (audioRef.current && Number.isFinite(audioRef.current.duration)) {
            setAudioDuration(audioRef.current.duration);
          }
        }}
        onPlay={() => setIsPlaying(true)}
        onPause={() => setIsPlaying(false)}
        onEnded={() => {
          setIsPlaying(false);
          playAdjacentTrack(1, true);
        }}
        onError={() => {
          setIsPlaying(false);
          if (playingFile) {
            setAudioError('Unable to decode this audio file in browser');
          }
        }}
      />

      {/* Expandable Full-View Now Playing Sheet (slides up from bottom player bar) */}
      {playingFile && showNowPlayingSheet && (() => {
        const sheetCover = !miniCoverError ? getPlayingCoverUrl(playingFile) : null;
        const sheetSynced = parseLrcText(playingFile.tags?.synced_lyrics || '');
        const sheetPlain = playingFile.tags?.lyrics || '';
        let sheetActiveIdx = -1;
        if (sheetSynced.length > 0) {
          for (let i = 0; i < sheetSynced.length; i++) {
            if (audioCurrentTime + 0.2 >= sheetSynced[i].seconds) {
              sheetActiveIdx = i;
            } else {
              break;
            }
          }
        }
        const currentQueueIdx = playerQueue.findIndex((t) => t.file_path === playingFile.file_path);
        const upNextTrack =
          currentQueueIdx >= 0 && currentQueueIdx + 1 < playerQueue.length
            ? playerQueue[currentQueueIdx + 1]
            : null;
        const folderPathOnly = playingFile.file_path
          ? playingFile.file_path.replace(/[\\/][^\\/]+$/, '')
          : '';

        return (
          <div className="now-playing-sheet-backdrop" onClick={() => setShowNowPlayingSheet(false)}>
            <div className="now-playing-sheet" onClick={(e) => e.stopPropagation()}>
              <div className="np-sheet-topbar">
                <div className="flex items-center gap-2.5 flex-wrap">
                  <span className="text-xs font-semibold text-primary flex items-center gap-1.5">
                    <Music size={14} /> Now Playing
                  </span>
                  {currentQueueIdx >= 0 && playerQueue.length > 0 && (
                    <span className="np-detail-pill font-mono">
                      {currentQueueIdx + 1} / {playerQueue.length}
                    </span>
                  )}
                  <button
                    type="button"
                    className={`btn-xs ${playerShuffle ? 'active-pill' : ''}`}
                    onClick={() => setPlayerShuffle((prev) => !prev)}
                    title={playerShuffle ? 'Shuffle On' : 'Shuffle Off'}
                  >
                    <Shuffle size={12} /> {playerShuffle ? 'Shuffle On' : 'Shuffle'}
                  </button>
                  <button
                    type="button"
                    className={`btn-xs ${playerRepeat !== 'off' ? 'active-pill' : ''}`}
                    onClick={() => setPlayerRepeat((prev) => (prev === 'off' ? 'all' : prev === 'all' ? 'one' : 'off'))}
                    title={`Repeat: ${playerRepeat}`}
                  >
                    <Repeat size={12} /> {playerRepeat === 'one' ? 'Repeat 1' : playerRepeat === 'all' ? 'Repeat All' : 'Repeat'}
                  </button>
                </div>

                <div className="flex items-center gap-1.5 flex-wrap">
                  {!playingFile.is_remote_stream && (
                    <>
                      <button
                        type="button"
                        className="btn-xs"
                        disabled={isFixingSheetMeta}
                        onClick={handleFixSheetMetadata}
                        title="Auto-match & embed metadata, cover art & lyrics"
                      >
                        {isFixingSheetMeta ? <RefreshCw size={12} className="animate-spin" /> : <Sparkles size={12} />}
                        {isFixingSheetMeta ? 'Fixing...' : 'Fix Metadata'}
                      </button>
                      <button
                        type="button"
                        className="btn-xs"
                        disabled={isFindingSheetLyrics}
                        onClick={handleFindSheetLyrics}
                        title="Find & embed synced lyrics for this song"
                      >
                        {isFindingSheetLyrics ? <RefreshCw size={12} className="animate-spin" /> : <FileText size={12} />}
                        {isFindingSheetLyrics ? 'Finding...' : 'Find Lyrics'}
                      </button>
                      <button
                        type="button"
                        className="btn-xs"
                        onClick={handleJumpToPlayingSong}
                        title="Jump to this song in Music Player"
                      >
                        <LocateFixed size={12} />
                      </button>
                      <button
                        type="button"
                        className="btn-xs"
                        onClick={() => {
                          requestDeleteFiles(
                            [playingFile.file_path],
                            'Delete Playing Song?',
                            `Permanently delete "${playingFile.file_name}" from disk?`
                          );
                        }}
                        title="Permanently delete this song from disk"
                        style={{ color: 'var(--color-danger)' }}
                      >
                        <Trash2 size={12} />
                      </button>
                    </>
                  )}
                  <button
                    type="button"
                    className="btn-xs"
                    onClick={() => setShowNowPlayingSheet(false)}
                    title="Minimize Now Playing (Esc)"
                  >
                    <ChevronDown size={14} /> Close
                  </button>
                </div>
              </div>

              <div className="np-sheet-body">
                {/* Left: Large Cover Art + Rich Metadata + Quick Actions + Up Next */}
                <div className="np-sheet-left">
                  <div className="np-sheet-cover">
                    {sheetCover ? (
                      <img src={sheetCover} alt="Album Cover" onError={() => setMiniCoverError(true)} />
                    ) : (
                      <Music size={64} className="text-muted opacity-60" />
                    )}
                  </div>
                  <div className="np-sheet-meta">
                    <h2 className="np-sheet-title">{playingFile.tags?.title || playingFile.file_name}</h2>
                    <button
                      type="button"
                      className="np-sheet-artist np-sheet-artist-btn"
                      onClick={() => {
                        const art = playingFile.tags?.artist;
                        if (art && art !== 'Unknown Artist') {
                          setShowNowPlayingSheet(false);
                          searchArtistOnline(art);
                        }
                      }}
                      title="Click to search this artist online in Downloader"
                    >
                      {playingFile.tags?.artist || 'Unknown Artist'}
                    </button>
                    {playingFile.tags?.album && playingFile.tags.album !== 'Unknown Album' && (
                      <div className="np-sheet-album">{playingFile.tags.album}</div>
                    )}
                    <div className="np-sheet-pills">
                      {playingFile.tags?.year && <span className="np-detail-pill">{playingFile.tags.year}</span>}
                      {playingFile.tags?.genre && playingFile.tags.genre !== 'Unknown Genre' && (
                        <span className="np-detail-pill">{playingFile.tags.genre}</span>
                      )}
                      {playingFile.format && <span className="np-detail-pill">{playingFile.format}</span>}
                      {playingFile.file_size_mb && <span className="np-detail-pill font-mono">{playingFile.file_size_mb} MB</span>}
                      {audioDuration > 0 && <span className="np-detail-pill font-mono">{formatTime(audioDuration)}</span>}
                      {playingFile.tags?.bpm && <span className="np-detail-pill font-mono">{playingFile.tags.bpm} BPM</span>}
                      {playingFile.tags?.key && <span className="np-detail-pill font-mono">{playingFile.tags.key}</span>}
                    </div>

                    {!playingFile.is_remote_stream && (
                      <div className="np-quick-actions">
                        <button type="button" className="btn-xs" onClick={openInlineSheetTagEditor} title="Edit this song's tags right here">
                          <Edit3 size={12} /> Edit Tags
                        </button>
                        <button type="button" className="btn-xs" onClick={handleRevealPlayingFile} title="Show file in Windows Explorer">
                          <FolderOpen size={12} /> Open Folder
                        </button>
                        <button
                          type="button"
                          className="btn-xs"
                          disabled={isMovingFiles}
                          onClick={() => handleMoveOrganizerFiles([playingFile.file_path])}
                          title="Move this song to another folder"
                        >
                          <FolderInput size={12} /> Move
                        </button>
                        {playingFile.tags?.artist && playingFile.tags.artist !== 'Unknown Artist' && (
                          <button
                            type="button"
                            className="btn-xs"
                            onClick={() => {
                              setShowNowPlayingSheet(false);
                              searchArtistOnline(playingFile.tags.artist);
                            }}
                            title={`Search songs by ${playingFile.tags.artist} online`}
                          >
                            <Globe size={12} /> Online
                          </button>
                        )}
                      </div>
                    )}

                    {upNextTrack && (
                      <button
                        type="button"
                        className="np-upnext-card"
                        onClick={() => playTrack(upNextTrack)}
                        title="Play next track now"
                      >
                        <span className="text-xxs text-muted uppercase font-semibold">Up Next</span>
                        <span className="text-xs font-semibold text-primary truncate">
                          {upNextTrack.tags?.title || upNextTrack.file_name}
                        </span>
                        <span className="text-xxs text-secondary truncate">
                          {upNextTrack.tags?.artist || 'Unknown Artist'}
                        </span>
                      </button>
                    )}
                  </div>
                </div>

                {/* Right: Tabbed Lyrics / Up Next Queue / Full Track Info */}
                <div className="np-sheet-lyrics">
                  <div className="np-right-header">
                    <div className="np-right-tabs">
                      <button
                        type="button"
                        className={`np-right-tab ${npRightTab === 'lyrics' ? 'active' : ''}`}
                        onClick={() => setNpRightTab('lyrics')}
                      >
                        <FileText size={12} /> Lyrics
                      </button>
                      <button
                        type="button"
                        className={`np-right-tab ${npRightTab === 'queue' ? 'active' : ''}`}
                        onClick={() => setNpRightTab('queue')}
                      >
                        <ListMusic size={12} /> Queue ({playerQueue.length})
                      </button>
                      <button
                        type="button"
                        className={`np-right-tab ${npRightTab === 'details' ? 'active' : ''}`}
                        onClick={() => setNpRightTab('details')}
                      >
                        <Sliders size={12} /> Track Info
                      </button>
                    </div>

                    {npRightTab === 'lyrics' && (sheetSynced.length > 0 || sheetPlain) && (
                      <div className="flex items-center gap-1 flex-wrap">
                        {sheetSynced.length > 0 && !playingFile.is_remote_stream && (
                          <>
                            <button type="button" className="btn-xs font-mono" onClick={() => handleShiftSheetLyrics(-500)} title="Make lyrics 0.5s earlier">-0.5s</button>
                            <button type="button" className="btn-xs font-mono" onClick={() => handleShiftSheetLyrics(500)} title="Make lyrics 0.5s later">+0.5s</button>
                          </>
                        )}
                        <button
                          type="button"
                          className="btn-xs font-mono"
                          onClick={() => setNpLyricsFontSize((s) => Math.max(0.82, +(s - 0.1).toFixed(2)))}
                          title="Smaller lyrics text"
                        >
                          A-
                        </button>
                        <button
                          type="button"
                          className="btn-xs font-mono"
                          onClick={() => setNpLyricsFontSize((s) => Math.min(1.5, +(s + 0.1).toFixed(2)))}
                          title="Larger lyrics text"
                        >
                          A+
                        </button>
                        <button type="button" className="btn-xs" onClick={handleCopySheetLyrics} title="Copy lyrics to clipboard">
                          <Copy size={11} />
                        </button>
                      </div>
                    )}
                  </div>

                  {npRightTab === 'lyrics' && (
                    sheetSynced.length > 0 ? (
                      <div className="np-sheet-lyrics-scroll">
                        {sheetSynced.map((line, idx) => {
                          const isActive = idx === sheetActiveIdx;
                          const isPast = sheetActiveIdx >= 0 && idx < sheetActiveIdx;
                          return (
                            <button
                              key={idx}
                              ref={isActive ? (el) => {
                                if (el && sheetActiveLyricRef.current !== el) {
                                  sheetActiveLyricRef.current = el;
                                  el.scrollIntoView({ behavior: 'smooth', block: 'center' });
                                }
                              } : null}
                              type="button"
                              className={`np-sheet-lyric-line ${isActive ? 'active' : ''} ${isPast ? 'past' : ''}`}
                              style={{ fontSize: `${isActive ? npLyricsFontSize + 0.16 : npLyricsFontSize}rem` }}
                              onClick={() => commitSeek(line.seconds)}
                              title={`Jump to ${line.time}`}
                            >
                              {line.text || '♪'}
                            </button>
                          );
                        })}
                      </div>
                    ) : sheetPlain ? (
                      <div className="np-sheet-plain-scroll" style={{ fontSize: `${npLyricsFontSize}rem` }}>
                        {sheetPlain}
                      </div>
                    ) : (
                      <div className="np-sheet-empty-lyrics">
                        <p className="text-sm text-muted">No embedded lyrics for this song yet.</p>
                        {!playingFile.is_remote_stream && (
                          <button
                            type="button"
                            className="btn-secondary text-xs mt-3"
                            disabled={isFindingSheetLyrics}
                            onClick={handleFindSheetLyrics}
                          >
                            <Sparkles size={13} /> Find &amp; Embed Synced Lyrics
                          </button>
                        )}
                      </div>
                    )
                  )}

                  {npRightTab === 'queue' && (
                    <div className="np-queue-scroll">
                      {playerQueue.length === 0 ? (
                        <div className="np-sheet-empty-lyrics">
                          <p className="text-xs text-muted">No playback queue active.</p>
                        </div>
                      ) : (
                        playerQueue.map((qTrack, idx) => {
                          const isCur = qTrack.file_path === playingFile.file_path;
                          return (
                            <button
                              key={`${qTrack.file_path}-${idx}`}
                              type="button"
                              className={`np-queue-row ${isCur ? 'active' : ''}`}
                              onClick={() => playTrack(qTrack)}
                            >
                              <span className="text-xxs font-mono text-muted" style={{ width: '24px', textAlign: 'right' }}>
                                {idx + 1}
                              </span>
                              <div className="min-w-0 flex-1 text-left">
                                <div className="text-xs font-semibold text-primary truncate">
                                  {qTrack.tags?.title || qTrack.file_name}
                                </div>
                                <div className="text-xxs text-muted truncate">
                                  {qTrack.tags?.artist || 'Unknown Artist'}
                                  {qTrack.tags?.album && qTrack.tags.album !== 'Unknown Album' ? ` · ${qTrack.tags.album}` : ''}
                                </div>
                              </div>
                              {isCur && <span className="badge badge-lyrics">Playing</span>}
                            </button>
                          );
                        })
                      )}
                    </div>
                  )}

                  {npRightTab === 'details' && (
                    <div className="np-details-scroll">
                      {isEditingSheetTags && sheetEditDraft ? (
                        <div className="flex flex-col gap-3">
                          <div className="flex items-center justify-between gap-2 flex-wrap">
                            <span className="text-xs font-semibold text-primary">Edit Track Metadata Directly</span>
                            <div className="flex items-center gap-2">
                              <button
                                type="button"
                                className="btn-xs"
                                disabled={isSavingSheetTags}
                                onClick={() => setIsEditingSheetTags(false)}
                              >
                                Cancel
                              </button>
                              <button
                                type="button"
                                className="btn-primary text-xs"
                                style={{ padding: '0.32rem 0.75rem' }}
                                disabled={isSavingSheetTags}
                                onClick={handleSaveSheetTags}
                              >
                                <Save size={12} /> {isSavingSheetTags ? 'Saving...' : 'Save Changes'}
                              </button>
                            </div>
                          </div>

                          <div className="np-details-grid">
                            {[
                              ['title', 'Title'],
                              ['artist', 'Artist'],
                              ['album', 'Album'],
                              ['album_artist', 'Album Artist'],
                              ['year', 'Year'],
                              ['genre', 'Genre'],
                              ['track_number', 'Track #'],
                              ['disc_number', 'Disc #'],
                              ['bpm', 'BPM'],
                              ['key', 'Key'],
                            ].map(([field, label]) => (
                              <div key={field} className="meta-field">
                                <label>{label}</label>
                                <input
                                  type="text"
                                  className="detail-input text-xs"
                                  value={sheetEditDraft[field] || ''}
                                  onChange={(e) =>
                                    setSheetEditDraft((prev) => ({ ...prev, [field]: e.target.value }))
                                  }
                                />
                              </div>
                            ))}
                          </div>

                          <div className="meta-field">
                            <label>Synced Lyrics (LRC)</label>
                            <textarea
                              className="textarea-lyrics font-mono"
                              style={{ minHeight: '95px' }}
                              placeholder="[00:12.34]Synced lyric line..."
                              value={sheetEditDraft.synced_lyrics || ''}
                              onChange={(e) =>
                                setSheetEditDraft((prev) => ({ ...prev, synced_lyrics: e.target.value }))
                              }
                            />
                          </div>

                          <div className="meta-field">
                            <label>Plain Lyrics</label>
                            <textarea
                              className="textarea-lyrics"
                              style={{ minHeight: '95px' }}
                              placeholder="Plain lyrics..."
                              value={sheetEditDraft.lyrics || ''}
                              onChange={(e) =>
                                setSheetEditDraft((prev) => ({ ...prev, lyrics: e.target.value }))
                              }
                            />
                          </div>
                        </div>
                      ) : (
                        <>
                          <div className="np-details-grid">
                            {[
                              ['Title', playingFile.tags?.title || playingFile.file_name],
                              ['Artist', playingFile.tags?.artist || '—'],
                              ['Album', playingFile.tags?.album || '—'],
                              ['Album Artist', playingFile.tags?.album_artist || '—'],
                              ['Year', playingFile.tags?.year || '—'],
                              ['Genre', playingFile.tags?.genre || '—'],
                              ['Track #', playingFile.tags?.track_number || '—'],
                              ['Disc #', playingFile.tags?.disc_number || '—'],
                              ['BPM', playingFile.tags?.bpm || '—'],
                              ['Key', playingFile.tags?.key || '—'],
                              ['Format', playingFile.format || '—'],
                              ['File Size', playingFile.file_size_mb ? `${playingFile.file_size_mb} MB` : '—'],
                              ['Duration', audioDuration > 0 ? formatTime(audioDuration) : '—'],
                              ['Lyrics', sheetSynced.length > 0 ? `Synced LRC (${sheetSynced.length} lines)` : sheetPlain ? 'Plain Lyrics' : 'None'],
                              ['File Name', playingFile.file_name || '—'],
                              ['Folder', folderPathOnly || '—'],
                            ].map(([label, val]) => (
                              <div key={label} className="np-detail-row">
                                <span className="np-detail-label">{label}</span>
                                <span className="np-detail-val" title={String(val)}>{val}</span>
                              </div>
                            ))}
                          </div>
                          {!playingFile.is_remote_stream && (
                            <div className="flex items-center gap-2 flex-wrap mt-3">
                              <button type="button" className="btn-primary text-xs" style={{ padding: '0.35rem 0.75rem' }} onClick={openInlineSheetTagEditor}>
                                <Edit3 size={12} /> Edit Tags Here
                              </button>
                              <button type="button" className="btn-secondary text-xs" style={{ padding: '0.35rem 0.75rem' }} onClick={handleEditPlayingInOrganizer}>
                                <Sliders size={12} /> Open in Organizer
                              </button>
                              <button
                                type="button"
                                className="btn-secondary text-xs"
                                style={{ padding: '0.35rem 0.75rem' }}
                                onClick={() => {
                                  navigator.clipboard?.writeText(playingFile.file_path).then(
                                    () => showStatus('File path copied!', 'success', 2000),
                                    () => {}
                                  );
                                }}
                              >
                                <Copy size={12} /> Copy Full Path
                              </button>
                              <button type="button" className="btn-secondary text-xs" style={{ padding: '0.35rem 0.75rem' }} onClick={handleRevealPlayingFile}>
                                <FolderOpen size={12} /> Show in Explorer
                              </button>
                            </div>
                          )}
                        </>
                      )}
                    </div>
                  )}
                </div>
              </div>
            </div>
          </div>
        );
      })()}

      {/* Docked Bottom Mini-Player (click bar or track info to expand Now Playing sheet) */}
      {playingFile && (
        <footer
          className="audio-player-bar glassify"
          style={{ cursor: 'pointer' }}
          onClick={() => setShowNowPlayingSheet(prev => !prev)}
          title="Click to expand song details, cover art & synced lyrics"
        >
          <div className="player-track-info">
            <div className="player-mini-cover">
              {!miniCoverError && getPlayingCoverUrl(playingFile) ? (
                <img
                  src={getPlayingCoverUrl(playingFile)}
                  alt=""
                  onError={() => setMiniCoverError(true)}
                />
              ) : (
                <Music size={18} className="text-success" />
              )}
            </div>
            <div className="flex flex-col min-w-0 flex-1">
              <span className="text-sm font-semibold truncate">
                {playingFile.tags?.title || playingFile.file_name}
              </span>
              <span className="text-xs text-secondary truncate">
                {audioError
                  ? <span className="text-error">{audioError}</span>
                  : (playingFile.tags?.artist || playingFile.format)}
              </span>
            </div>
            <button
              type="button"
              className="player-ctrl-btn"
              onClick={handleJumpToPlayingSong}
              title="Jump to currently playing song in Music Player"
              aria-label="Jump to currently playing song"
            >
              <LocateFixed size={15} />
            </button>
            <span className="player-expand-hint" aria-hidden="true">
              {showNowPlayingSheet ? <ChevronDown size={15} /> : <ChevronUp size={15} />}
            </span>
          </div>

          <div className="player-controls-col" onClick={(e) => e.stopPropagation()}>
            <div className="player-transport">
              <button
                className="player-ctrl-btn"
                onClick={() => playAdjacentTrack(-1)}
                disabled={(() => {
                  if (playingFile.is_remote_stream) {
                    return downloaderResults.findIndex(t => t.id === playingFile.id) <= 0;
                  }
                  const activeList = playerQueue.some(f => f.file_path === playingFile.file_path) ? playerQueue : files;
                  if (playerShuffle || playerRepeat === 'all') return activeList.length <= 1;
                  return activeList.findIndex(f => f.file_path === playingFile.file_path) <= 0;
                })()}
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
                  if (playingFile.is_remote_stream) {
                    const idx = downloaderResults.findIndex(t => t.id === playingFile.id);
                    return idx === -1 || idx >= downloaderResults.length - 1;
                  }
                  const activeList = playerQueue.some(f => f.file_path === playingFile.file_path) ? playerQueue : files;
                  if (playerShuffle || playerRepeat === 'all') return activeList.length <= 1;
                  const idx = activeList.findIndex(f => f.file_path === playingFile.file_path);
                  return idx === -1 || idx >= activeList.length - 1;
                })()}
                title="Next track"
              >
                <SkipForward size={16} />
              </button>
            </div>
            <div className="player-seek-row">
              <span className="player-time">
                {formatTime(seekPreviewTime !== null ? seekPreviewTime : audioCurrentTime)}
              </span>
              <input
                type="range"
                className="player-range"
                style={{
                  '--range-pct': `${audioDuration > 0 ? Math.min(100, Math.max(0, ((seekPreviewTime !== null ? seekPreviewTime : audioCurrentTime) / audioDuration) * 100)) : 0}%`
                }}
                min={0}
                max={audioDuration || 0}
                step="0.1"
                value={seekPreviewTime !== null ? seekPreviewTime : Math.min(audioCurrentTime, audioDuration || 0)}
                onPointerDown={() => { isSeekingRef.current = true; }}
                onPointerUp={(e) => {
                  isSeekingRef.current = false;
                  commitSeek(parseFloat(e.currentTarget.value));
                }}
                onPointerCancel={() => {
                  isSeekingRef.current = false;
                  setSeekPreviewTime(null);
                }}
                onChange={handleSeekChange}
                disabled={!audioDuration}
              />
              <span className="player-time">{formatTime(audioDuration)}</span>
            </div>
          </div>

          <div className="player-volume" onClick={(e) => e.stopPropagation()}>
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
              style={{
                maxWidth: '90px',
                '--range-pct': `${(isMuted ? 0 : audioVolume) * 100}%`
              }}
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

      {/* Organizer Batch Tag Editor Modal */}
      {showOrgBatchEditModal && (
        <div
          className="overlay"
          style={{ zIndex: 120 }}
          onClick={() => {
            if (!isSavingOrgBatchEdit) setShowOrgBatchEditModal(false);
          }}
        >
          <div
            className="glass-panel"
            style={{ width: 'min(580px, 92vw)', padding: '1.25rem' }}
            onClick={(e) => e.stopPropagation()}
          >
            <div className="flex items-center justify-between gap-2 mb-2">
              <div className="text-sm font-bold text-primary flex items-center gap-2">
                <Edit3 size={15} /> Batch Edit Metadata ({selectedOrganizerFiles.length} tracks)
              </div>
              <button
                type="button"
                className="btn-xs"
                disabled={isSavingOrgBatchEdit}
                onClick={() => setShowOrgBatchEditModal(false)}
              >
                <X size={13} />
              </button>
            </div>
            <p className="text-xs text-secondary mb-3">
              Only fields you type into will be updated across the selected tracks. Blank fields keep each track&apos;s existing value (Title, Cover Art &amp; Lyrics are always preserved).
            </p>

            <div className="np-details-grid mb-4">
              {[
                ['artist', 'Artist'],
                ['album', 'Album'],
                ['album_artist', 'Album Artist'],
                ['genre', 'Genre'],
                ['year', 'Year'],
                ['disc_number', 'Disc #'],
              ].map(([field, label]) => (
                <div key={field} className="meta-field">
                  <label>{label}</label>
                  <input
                    type="text"
                    className="detail-input text-xs"
                    placeholder={orgBatchPlaceholders[field] || 'Leave empty to keep'}
                    value={orgBatchDraft[field] || ''}
                    onChange={(e) =>
                      setOrgBatchDraft((prev) => ({ ...prev, [field]: e.target.value }))
                    }
                  />
                </div>
              ))}
            </div>

            <div className="flex items-center justify-end gap-2">
              <button
                type="button"
                className="btn-secondary text-xs"
                disabled={isSavingOrgBatchEdit}
                onClick={() => setShowOrgBatchEditModal(false)}
              >
                Cancel
              </button>
              <button
                type="button"
                className="btn-primary text-xs"
                disabled={isSavingOrgBatchEdit}
                onClick={handleSaveOrganizerBatchPatch}
              >
                <Save size={13} /> {isSavingOrgBatchEdit ? 'Applying...' : `Apply to ${selectedOrganizerFiles.length} Tracks`}
              </button>
            </div>
          </div>
        </div>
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
