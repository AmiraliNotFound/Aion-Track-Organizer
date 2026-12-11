import React, { useState, useEffect } from 'react';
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
  const [showAddCustomModelModal, setShowAddCustomModelModal] = useState(false);
  const [customModelName, setCustomModelName] = useState('');
  const [customAddedModels, setCustomAddedModels] = useState([]);
  const [registrySearchQuery, setRegistrySearchQuery] = useState('');

  // Fetch active model config and model list from backend on mount
  useEffect(() => {
    const initGemini = async () => {
      try {
        // Fetch active model
        const configRes = await fetch(`${API_BASE}/gemini/config`);
        const configData = await configRes.json();
        if (configRes.ok) {
          setGeminiFallbackModels(configData.fallback_models || []);
        }
        
        // Fetch models list
        const modelsRes = await fetch(`${API_BASE}/gemini/models`);
        const modelsData = await modelsRes.json();
        if (modelsRes.ok) {
          setGeminiModels(modelsData.models);
          setApiKeyStatus(modelsData.api_key_status);
        }

        // Load custom models from localStorage
        const savedCustom = localStorage.getItem('customGeminiModels');
        if (savedCustom) {
          const parsed = JSON.parse(savedCustom);
          setCustomAddedModels(parsed);
          
          // Append custom models to selection list if they aren't already fetched
          setGeminiModels(prev => {
            const existingNames = prev.map(m => m.name);
            const customToAdd = parsed
              .filter(name => !existingNames.includes(name))
              .map(name => ({
                name: name,
                display_name: name.replace('models/', '') + ' (Custom)',
                description: 'Custom added user model.',
                supported: true,
                is_custom: true
              }));
            return [...prev, ...customToAdd];
          });
        }
      } catch (err) {
        console.error('Failed to fetch Gemini configuration:', err);
      }
    };
    initGemini();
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

  const handleAddCustomModel = (modelName) => {
    if (!modelName.trim()) return;
    const cleanName = modelName.trim().startsWith('models/') ? modelName.trim() : `models/${modelName.trim()}`;
    
    if (customAddedModels.includes(cleanName)) {
      showStatus('Model is already in your list!', 'warning');
      return;
    }

    const updated = [...customAddedModels, cleanName];
    setCustomAddedModels(updated);
    localStorage.setItem('customGeminiModels', JSON.stringify(updated));

    // Append to active selection models list
    setGeminiModels(prev => [
      ...prev,
      {
        name: cleanName,
        display_name: cleanName.replace('models/', '') + ' (Custom)',
        description: 'Custom added user model.',
        supported: true,
        is_custom: true
      }
    ]);

    setCustomModelName('');
    showStatus(`Added custom model: ${cleanName}`, 'success');
  };

  const handleRemoveCustomModel = (modelName) => {
    const updated = customAddedModels.filter(m => m !== modelName);
    setCustomAddedModels(updated);
    localStorage.setItem('customGeminiModels', JSON.stringify(updated));

    setGeminiModels(prev => prev.filter(m => m.name !== modelName));
    
    // Fallback if active model was deleted
    if (activeGeminiModel === modelName) {
      handleSelectActiveModel('models/gemini-1.5-flash');
    }
    showStatus(`Removed custom model: ${modelName}`, 'success');
  };

  // Batch Organizer State
  const [selectedOrganizerFiles, setSelectedOrganizerFiles] = useState([]);
  const [batchMatches, setBatchMatches] = useState({});
  const [batchState, setBatchState] = useState('idle'); // 'idle', 'matching', 'saving'
  const [batchProgress, setBatchProgress] = useState({ current: 0, total: 0, text: '' });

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
    setBatchState('matching');
    setBatchProgress({ current: 0, total: selectedOrganizerFiles.length, text: 'Preparing batch identification...' });
    
    let count = 0;
    let matchedCount = 0;
    
    for (const filePath of selectedOrganizerFiles) {
      count++;
      setBatchProgress(prev => ({ 
        ...prev, 
        current: count, 
        text: `Identifying track ${count} of ${selectedOrganizerFiles.length}...` 
      }));
      
      try {
        const res = await fetch(`${API_BASE}/identify`, {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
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
        console.error(`Batch identify failed for ${filePath}:`, err);
      }
    }
    
    setBatchState('idle');
    showStatus(
      matchedCount > 0
        ? `Identified ${matchedCount} of ${selectedOrganizerFiles.length} track(s) successfully`
        : 'Could not identify any of the selected tracks',
      matchedCount > 0 ? 'success' : 'warning'
    );
  };

  const runBatchSave = async () => {
    const filesToSave = selectedOrganizerFiles.filter(filePath => batchMatches[filePath]);
    if (filesToSave.length === 0) {
      showStatus('No matches are ready to be saved. Run "Auto-Match Selected" first.', 'warning');
      return;
    }
    
    setBatchState('saving');
    setBatchProgress({ current: 0, total: filesToSave.length, text: 'Applying batch updates...' });
    
    let count = 0;
    const succeededFiles = [];
    const failedFiles = [];
    let moveWarnings = 0;

    for (const filePath of filesToSave) {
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
          body: JSON.stringify(payload)
        });
        const data = await res.json().catch(() => ({}));
        if (res.ok && data.success) {
          succeededFiles.push(filePath);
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
        failedFiles.push({ filePath, error: err.message || 'Network error' });
        console.error(`Batch save failed for ${filePath}:`, err);
      }
    }
    
    // Clear batch matches and selection only for succeeded files so failed ones can be retried
    if (succeededFiles.length > 0) {
      setBatchMatches(prev => {
        const next = { ...prev };
        succeededFiles.forEach(f => delete next[f]);
        return next;
      });
      setSelectedOrganizerFiles(prev => prev.filter(f => !succeededFiles.includes(f)));
    }
    
    setBatchState('idle');
    if (failedFiles.length === 0 && moveWarnings === 0) {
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
      } else {
        showStatus(data.detail || 'Failed to scan directory', 'error');
      }
    } catch (err) {
      showStatus('Failed to connect to backend api', 'error');
    } finally {
      setIsScanning(false);
    }
  };

  const handleSelectFile = (file) => {
    setSelectedFile(file);
    setEditedMeta({ ...file.tags });
    setManualSearchQuery('');
  };

  const handleFieldChange = (key, value) => {
    setEditedMeta(prev => ({
      ...prev,
      [key]: value
    }));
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

      const res = await fetch(`${API_BASE}/write-tags`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify(payload)
      });
      const data = await res.json();

      if (res.ok && data.success) {
        const savedPath = selectedFile.file_path;
        setBatchMatches(prev => {
          if (!prev[savedPath]) return prev;
          const next = { ...prev };
          delete next[savedPath];
          return next;
        });
        setSelectedOrganizerFiles(prev => prev.filter(p => p !== savedPath));
        showStatus(data.move_error ? `Tags saved, but file move failed: ${data.move_error}` : 'Tags saved successfully!', data.move_error ? 'warning' : 'success');
        setShowDiffModal(false);
        // Refresh scanned files
        performScan(scanPath);
        // Clear selection or update local selection
        setSelectedFile(null);
        setEditedMeta(null);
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
                    <Trash2 size={12} /> Clear Selection
                  </button>
                </div>
              </div>

              {/* Progress indicators */}
              {batchState !== 'idle' && (
                <div className="mt-2">
                  <div className="flex justify-between text-xs text-secondary mb-1">
                    <span>{batchProgress.text}</span>
                    <span>{batchProgress.current} / {batchProgress.total}</span>
                  </div>
                  <div style={{ height: '4px', background: 'rgba(255, 255, 255, 0.05)', borderRadius: '2px', overflow: 'hidden' }}>
                    <div style={{ 
                      height: '100%', 
                      background: 'linear-gradient(95deg, var(--accent-primary), var(--accent-secondary))', 
                      width: `${(batchProgress.current / batchProgress.total) * 100}%`,
                      transition: 'width 0.2s ease-in-out'
                    }}></div>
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
                
                {files.map((file) => (
                  <div 
                    key={file.file_path} 
                    className={`file-row ${selectedFile?.file_path === file.file_path ? 'selected' : ''}`}
                    onClick={() => handleSelectFile(file)}
                  >
                    <div onClick={(e) => e.stopPropagation()} style={{ display: 'flex', alignItems: 'center' }}>
                      <input 
                        type="checkbox" 
                        checked={selectedOrganizerFiles.includes(file.file_path)} 
                        onChange={() => handleToggleSelectFile(file.file_path)} 
                      />
                    </div>

                    <div className="file-name-cell">
                      <span>{file.file_name}</span>
                      <span className="file-path-sub">{file.file_path}</span>
                    </div>
                    
                    <span>{file.file_size_mb} MB</span>
                    
                    <span>
                      <span className="badge badge-lyrics">{file.format}</span>
                    </span>
                    
                    <div className="flex gap-2" style={{ flexWrap: 'wrap' }}>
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

                    <div onClick={(e) => e.stopPropagation()}>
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
                    </div>
                  </div>
                ))}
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
                  <span>Verify Proposed Metadata</span>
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
                      {proposedMeta.artist && proposedMeta.title
                        ? `${proposedMeta.artist} - ${proposedMeta.title}.${selectedFile?.format?.toLowerCase() || 'mp3'}`
                        : proposedMeta.title || selectedFile?.file_name}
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
                  <span className="text-muted text-xs">{selectedFile.format}</span>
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
              <div className="details-header">
                <span>Application Settings</span>
              </div>

              {/* ── PRESET PIPELINE TIERS ── */}
              <div className="settings-card mb-4">
                <div className="settings-card-title">Pipeline Presets</div>
                <div className="text-xs text-secondary mb-3">
                  Quick-load a pre-configured pipeline. You can fine-tune individual steps below.
                </div>
                <div className="preset-tiers-grid">
                  {PIPELINE_PRESETS.map(preset => {
                    const activeIds = pipelineOrder.filter(s => s.enabled).map(s => s.id);
                    const presetIds = preset.steps.filter(s => s.enabled).map(s => s.id);
                    const isActive = JSON.stringify(activeIds.sort()) === JSON.stringify(presetIds.sort())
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

              {/* ── DATA PROCESSING PIPELINE ── */}
              <div className="settings-card mb-4">
                <div className="settings-card-title">Data Processing Pipeline</div>
                <div className="text-xs text-secondary mb-3 flex items-center gap-3">
                  <span>Drag to reorder (highest priority = top). Color legend:</span>
                  <span className="pipeline-legend-dot tier-free">Free</span>
                  <span className="pipeline-legend-dot tier-key">Needs Key</span>
                  <span className="pipeline-legend-dot tier-premium">Premium</span>
                </div>

                <div className="flex flex-col gap-2 mb-4">
                  {pipelineOrder.map((step, idx) => {
                    const meta = PIPELINE_STEP_META[step.id] || { label: step.id, tier: 'free', desc: '' };
                    const tierColors = { free: '#22c55e', key: '#f59e0b', premium: '#a855f7' };
                    const tierColor = tierColors[meta.tier] || '#6b7280';
                    return (
                      <div
                        key={step.id}
                        className={`pipeline-step-row ${!step.enabled ? 'disabled' : ''}`}
                        style={{ borderLeft: `3px solid ${step.enabled ? tierColor : 'rgba(255,255,255,0.08)'}` }}
                      >
                        <label className="flex items-center gap-3 cursor-pointer flex-grow min-w-0">
                          <input
                            type="checkbox"
                            checked={step.enabled}
                            onChange={() => togglePipelineStep(step.id)}
                          />
                          <div className="flex flex-col min-w-0">
                            <span className="text-sm font-medium" style={{ color: step.enabled ? '#f0f0f0' : '#555' }}>
                              <span className="text-muted text-xs font-mono" style={{ marginRight: '0.4rem' }}>{(idx + 1).toString().padStart(2, '0')}.</span>
                              {meta.label}
                            </span>
                            <span className="text-xxs truncate" style={{ color: step.enabled ? '#888' : '#444', paddingLeft: '1.5rem' }}>{meta.desc}</span>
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

                <div className="border-t border-[var(--border-color)] pt-3 mt-2">
                  <label className="flex flex-col gap-1">
                    <div className="flex items-center gap-2">
                      <input
                        type="checkbox"
                        checked={useGeminiFinal}
                        onChange={(e) => {
                          setUseGeminiFinal(e.target.checked);
                          localStorage.setItem('useGeminiFinal', e.target.checked);
                        }}
                      />
                      <span className="text-sm font-semibold" style={{ color: '#a855f7' }}>✦ Gemini Final Aggregator</span>
                    </div>
                    <span className="text-xs text-secondary ml-6">
                      Sends all harvested metadata to Gemini for smart conflict resolution and final cleanup. Highly recommended when Gemini key is set.
                    </span>
                  </label>
                </div>
              </div>

              {/* ── FILE ORGANIZATION ── */}
              <div className="settings-card mb-4">
                <div className="settings-card-title">File Organization</div>
                <div className="text-xs text-secondary mb-3">
                  Configure how files are renamed and moved when applying tags.
                </div>
                <div className="flex flex-col gap-3">
                  <label className="flex items-center gap-2">
                    <input
                      type="checkbox"
                      checked={organizeEnabled}
                      onChange={(e) => {
                        setOrganizeEnabled(e.target.checked);
                        localStorage.setItem('organizeEnabled', e.target.checked);
                      }}
                    />
                    <span className="text-sm">Auto-organize files on save</span>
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
                    <div className="text-xs text-muted mt-1">
                      Tokens: <code>{'{artist}'}</code> <code>{'{album}'}</code> <code>{'{year}'}</code> <code>{'{track_number:02d}'}</code> <code>{'{title}'}</code>
                    </div>
                  </div>
                </div>
              </div>

              {/* ── GEMINI AI ── */}
              <div className="details-header" style={{ marginTop: '1.5rem' }}>
                <span>Gemini AI</span>
                <span className={`badge ${apiKeyStatus === 'configured' ? 'badge-identified' : 'badge-unidentified'}`}>
                  {apiKeyStatus === 'configured' ? '✓ API Key Configured' : '⚠ API Key Missing'}
                </span>
              </div>

              <div className="settings-card">
                <div className="settings-card-title">Fallback Model Priority</div>
                <div className="text-xs text-secondary mb-3">
                  Models are tried in order. If the first fails (rate limit, unavailability), the next is used automatically.
                </div>

                <div className="flex flex-col gap-2 mb-3">
                  {geminiFallbackModels.map((modelName, index) => {
                    const m = geminiModels.find(gm => gm.name === modelName);
                    const displayName = m ? m.display_name : modelName;
                    const status = testStatuses[modelName];
                    return (
                      <div key={`${modelName}-${index}`} className="pipeline-step-row" style={{ borderLeft: '3px solid #a855f7' }}>
                        <div className="flex items-center gap-3 flex-grow min-w-0">
                          <span className="text-muted text-xs font-mono flex-shrink-0">{(index + 1).toString().padStart(2,'0')}.</span>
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
                            [l[index-1], l[index]] = [l[index], l[index-1]];
                            handleUpdateFallbackModels(l);
                          }}>↑</button>
                          <button className="btn-xs" disabled={index === geminiFallbackModels.length - 1} onClick={() => {
                            const l = [...geminiFallbackModels];
                            [l[index+1], l[index]] = [l[index], l[index+1]];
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
                    <div className="text-sm text-error p-2">⚠ No models configured — API calls will fail.</div>
                  )}
                </div>

                {/* Add model manually */}
                <div className="flex gap-2 pt-3 border-t border-[var(--border-color)]">
                  <input
                    type="text"
                    className="detail-input flex-1 text-xs font-mono"
                    placeholder="e.g. models/gemini-2.0-flash"
                    value={customModelName}
                    onChange={(e) => setCustomModelName(e.target.value)}
                    onKeyDown={(e) => { if (e.key === 'Enter') handleAddCustomModel(customModelName); }}
                  />
                  <button
                    className="btn-primary"
                    style={{ whiteSpace: 'nowrap', padding: '0.4rem 0.9rem' }}
                    onClick={() => handleAddCustomModel(customModelName)}
                  >
                    + Add Model
                  </button>
                </div>
                <div className="text-xxs text-muted mt-2">
                  Full model list: <a href="https://ai.google.dev/gemini-api/docs/models" target="_blank" rel="noreferrer" style={{ color: 'var(--accent-primary)' }}>ai.google.dev/gemini-api/docs/models</a>
                </div>
              </div>
            </div>
          )}

        </section>
      </main>

      {/* METADATA DIFF VIEWER — now rendered inline in the details panel, no popup */}

      {/* ADD CUSTOM GEMINI MODEL MODAL */}
      {showAddCustomModelModal && (
        <div className="overlay">
          <div className="add-model-modal glass-panel glass-panel-glow">
            <h3 className="details-header" style={{ marginBottom: '0.5rem' }}>Add Gemini Model</h3>
            <p className="text-xs text-secondary mb-4">
              Enter a model identifier manually or pick one from the registry below to test and add.
            </p>

            {/* Manual input */}
            <div className="settings-card mb-4">
              <div className="settings-card-title mb-2">Manual Model Identifier</div>
              <div className="model-select-row">
                <input 
                  type="text" 
                  className="detail-input flex-1"
                  placeholder="e.g. models/gemini-2.0-pro-exp"
                  value={customModelName}
                  onChange={(e) => setCustomModelName(e.target.value)}
                />
                <button 
                  className="btn-xs"
                  onClick={() => handleAddCustomModel(customModelName)}
                  style={{ background: 'linear-gradient(135deg, var(--accent-primary), var(--accent-secondary))', color: '#fff', border: 'none', padding: '0.4rem 0.75rem' }}
                >
                  Add
                </button>
              </div>
            </div>

            {/* Registry Search */}
            <div className="mb-2">
              <div className="flex justify-between items-center mb-2">
                <span className="settings-card-title">Search Available Models</span>
                <input 
                  type="text" 
                  className="detail-input" 
                  placeholder="Filter..." 
                  style={{ width: '160px', padding: '0.3rem 0.5rem', fontSize: '0.8rem' }}
                  value={registrySearchQuery}
                  onChange={(e) => setRegistrySearchQuery(e.target.value)}
                />
              </div>
              
              <div className="modal-search-list">
                {geminiModels
                  .filter(m => !m.is_custom)
                  .filter(m => m.name.toLowerCase().includes(registrySearchQuery.toLowerCase()) || m.display_name.toLowerCase().includes(registrySearchQuery.toLowerCase()))
                  .map(model => {
                    const status = testStatuses[model.name];
                    return (
                      <div key={model.name} className="modal-search-item">
                        <div className="model-info">
                          <div className="model-name" style={{ fontSize: '0.8rem' }}>{model.display_name}</div>
                          <div className="model-id">{model.name}</div>
                        </div>
                        <div className="model-actions">
                          {status && (
                            <span className={`status-dot ${status.state}`}></span>
                          )}
                          <button 
                            className="btn-xs"
                            onClick={() => testModelAvailability(model.name)}
                            disabled={status?.state === 'testing'}
                          >
                            {status?.state === 'testing' ? '...' : 'Test'}
                          </button>
                          <button 
                            className="btn-xs"
                            onClick={() => handleAddCustomModel(model.name)}
                            style={{ background: 'linear-gradient(135deg, var(--accent-cyan), var(--accent-primary))', color: '#fff', border: 'none' }}
                          >
                            Add
                          </button>
                        </div>
                      </div>
                    );
                  })}
              </div>
            </div>

            {/* Actions */}
            <div className="flex justify-end mt-4">
              <button 
                className="btn-secondary" 
                onClick={() => {
                  setShowAddCustomModelModal(false);
                  setRegistrySearchQuery('');
                }}
                style={{ padding: '0.5rem 1.25rem' }}
              >
                Close
              </button>
            </div>
          </div>
        </div>
      )}

    </div>
  );
}
