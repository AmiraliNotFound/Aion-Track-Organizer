import React, { useState, useEffect, useMemo, useRef } from 'react';
import {
  Music,
  Play,
  Pause,
  FolderOpen,
  FolderPlus,
  RefreshCw,
  Search,
  Heart,
  Plus,
  Trash2,
  Shuffle,
  Repeat,
  ListMusic,
  Disc,
  User,
  Tag,
  Calendar,
  Clock,
  X,
  Save,
  Sparkles,
  ArrowLeft,
  Globe,
  LocateFixed,
  ChevronDown,
  FolderInput,
  Download,
  Edit3,
} from 'lucide-react';

const CATEGORIES = [
  { id: 'all', label: 'All Songs', icon: Music },
  { id: 'folder', label: 'Location / Folders', icon: FolderOpen },
  { id: 'artist', label: 'Artists', icon: User },
  { id: 'album', label: 'Albums', icon: Disc },
  { id: 'genre', label: 'Genres', icon: Tag },
  { id: 'year', label: 'Years', icon: Calendar },
  { id: 'recent', label: 'Recently Added', icon: Clock },
  { id: 'favorites', label: 'Favorites', icon: Heart },
  { id: 'playlist', label: 'Playlists', icon: ListMusic },
];

export default function MusicPlayerView({
  apiBase,
  defaultSourceDir,
  playingFile,
  isPlaying,
  audioCurrentTime,
  onPlayTrack,
  onTogglePlayPause,
  onSeek,
  playerShuffle,
  onToggleShuffle,
  playerRepeat,
  onCycleRepeat,
  browseForFolder,
  showStatus,
  formatTime,
  parseLrcText,
  onSearchArtistOnline,
  onStopPlayback,
  onTrackUpdated,
  jumpToPlayingSignal,
}) {
  // Multi-directory sources
  const [sourceDirs, setSourceDirs] = useState(() => {
    try {
      const saved = JSON.parse(localStorage.getItem('aion_player_dirs') || 'null');
      if (Array.isArray(saved) && saved.length > 0) return saved;
    } catch {}
    return defaultSourceDir ? [defaultSourceDir] : [];
  });

  const [tracks, setTracks] = useState([]);
  const [isScanning, setIsScanning] = useState(false);
  const [activeCategory, setActiveCategory] = useState('all');
  const [selectedGroup, setSelectedGroup] = useState('');
  const [albumOriginArtist, setAlbumOriginArtist] = useState('');
  const [artistSortBy, setArtistSortBy] = useState('name');
  const [artistSortDir, setArtistSortDir] = useState('asc'); // 'asc' | 'desc'
  const [searchQuery, setSearchQuery] = useState('');
  const [sortBy, setSortBy] = useState('title');
  const [trackSortDir, setTrackSortDir] = useState('asc'); // 'asc' | 'desc'

  // Favorites (set of file_paths)
  const [favorites, setFavorites] = useState(() => {
    try {
      const saved = JSON.parse(localStorage.getItem('aion_player_favorites') || '[]');
      return Array.isArray(saved) ? saved : [];
    } catch {
      return [];
    }
  });

  // User Playlists: [{ id, name, tracks: [file_path, ...] }]
  const [playlists, setPlaylists] = useState(() => {
    try {
      const saved = JSON.parse(localStorage.getItem('aion_player_playlists') || '[]');
      return Array.isArray(saved) ? saved : [];
    } catch {
      return [];
    }
  });
  const [newPlaylistName, setNewPlaylistName] = useState('');
  const [playlistMenuTrack, setPlaylistMenuTrack] = useState(null);

  // Live lyrics lookup & direct metadata fix state
  const [fetchedLyricsMap, setFetchedLyricsMap] = useState({});
  const [isFindingNowLyrics, setIsFindingNowLyrics] = useState(false);
  const [isSavingNowLyrics, setIsSavingNowLyrics] = useState(false);
  const [fixingTrackPath, setFixingTrackPath] = useState('');
  const [coverBustMap, setCoverBustMap] = useState({});
  const [selectedPaths, setSelectedPaths] = useState([]);
  const [isBatchPlayerBusy, setIsBatchPlayerBusy] = useState(false);
  const [editingTrack, setEditingTrack] = useState(null);
  const [editDraft, setEditDraft] = useState(null);
  const [isSavingTrackEdit, setIsSavingTrackEdit] = useState(false);
  const [showBatchTagModal, setShowBatchTagModal] = useState(false);
  const [batchTagDraft, setBatchTagDraft] = useState({});
  const [batchTagPlaceholders, setBatchTagPlaceholders] = useState({});
  const [isSavingBatchTags, setIsSavingBatchTags] = useState(false);

  // Smart Playlist Song Finder state
  const [showPlaylistFinder, setShowPlaylistFinder] = useState(false);
  const [finderQuery, setFinderQuery] = useState('');
  const [finderArtists, setFinderArtists] = useState([]);
  const [finderGenres, setFinderGenres] = useState([]);
  const [finderYears, setFinderYears] = useState([]);
  const [openFinderDropdown, setOpenFinderDropdown] = useState(''); // '' | 'artist' | 'genre' | 'year'
  const [dropdownFilterText, setDropdownFilterText] = useState('');
  const [finderSelected, setFinderSelected] = useState([]);
  const [jumpFlashPath, setJumpFlashPath] = useState('');
  const [pendingScrollToPlaying, setPendingScrollToPlaying] = useState(false);

  const activeLyricRef = useRef(null);
  const playingRowRef = useRef(null);
  const finderDropdownAreaRef = useRef(null);

  useEffect(() => {
    if (!openFinderDropdown) return;
    const onDocClick = (e) => {
      if (finderDropdownAreaRef.current && !finderDropdownAreaRef.current.contains(e.target)) {
        setOpenFinderDropdown('');
        setDropdownFilterText('');
      }
    };
    document.addEventListener('mousedown', onDocClick);
    return () => document.removeEventListener('mousedown', onDocClick);
  }, [openFinderDropdown]);

  useEffect(() => {
    setSelectedPaths([]);
    setFinderSelected([]);
    if (activeCategory === 'playlist' && selectedGroup) {
      const pl = playlists.find((p) => p.id === selectedGroup);
      setShowPlaylistFinder(Boolean(pl && pl.tracks.length === 0));
    } else {
      setShowPlaylistFinder(false);
    }
  }, [activeCategory, selectedGroup]);

  const playerPrefsLoadedRef = useRef(false);

  // Hydrate Player source dirs & favorites from persistent Drive C preferences
  useEffect(() => {
    fetch(`${apiBase}/user-data/preferences`)
      .then((r) => r.json())
      .then((data) => {
        if (data && data.success && data.preferences) {
          const p = data.preferences;
          if (Array.isArray(p.player_dirs) && p.player_dirs.length > 0) {
            setSourceDirs(p.player_dirs);
          }
          if (Array.isArray(p.player_favorites)) {
            setFavorites(p.player_favorites);
          }
        }
      })
      .catch(() => {})
      .finally(() => {
        playerPrefsLoadedRef.current = true;
      });
  }, [apiBase]);

  // Seed Player source dir from independent Default Music Player Folder if none configured yet
  useEffect(() => {
    if (defaultSourceDir && sourceDirs.length === 0) {
      setSourceDirs([defaultSourceDir]);
    }
  }, [defaultSourceDir]);

  // Persist source dirs (localStorage + Drive C preferences.json)
  useEffect(() => {
    try {
      localStorage.setItem('aion_player_dirs', JSON.stringify(sourceDirs));
    } catch {}
    if (!playerPrefsLoadedRef.current) return;
    fetch(`${apiBase}/user-data/preferences`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ preferences: { player_dirs: sourceDirs } }),
    }).catch(() => {});
  }, [sourceDirs, apiBase]);

  // Persist favorites (localStorage + Drive C preferences.json)
  useEffect(() => {
    try {
      localStorage.setItem('aion_player_favorites', JSON.stringify(favorites));
    } catch {}
    if (!playerPrefsLoadedRef.current) return;
    fetch(`${apiBase}/user-data/preferences`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ preferences: { player_favorites: favorites } }),
    }).catch(() => {});
  }, [favorites, apiBase]);

  // Load playlists from Drive C backend on mount (auto-migrating any localStorage playlists if backend is empty)
  useEffect(() => {
    fetch(`${apiBase}/player/playlists`)
      .then((r) => r.json())
      .then((data) => {
        if (data.success && Array.isArray(data.playlists)) {
          if (data.playlists.length > 0) {
            setPlaylists(data.playlists);
            try {
              localStorage.setItem('aion_player_playlists', JSON.stringify(data.playlists));
            } catch {}
          } else {
            try {
              const local = JSON.parse(localStorage.getItem('aion_player_playlists') || '[]');
              if (Array.isArray(local) && local.length > 0) {
                fetch(`${apiBase}/player/playlists`, {
                  method: 'POST',
                  headers: { 'Content-Type': 'application/json' },
                  body: JSON.stringify({ playlists: local }),
                }).catch(() => {});
              }
            } catch {}
          }
        }
      })
      .catch(() => {});
  }, [apiBase]);

  const handleExportPlaylist = (plId, fmt = 'm3u8') => {
    const pl = playlists.find((p) => p.id === plId);
    if (!pl) return;
    if (!pl.tracks || pl.tracks.length === 0) {
      showStatus('Add at least one song to this playlist before exporting.', 'warning');
      return;
    }
    browseForFolder(
      sourceDirs[0] || defaultSourceDir || '',
      `Choose Folder to Save "${pl.name}.${fmt}"`,
      async (chosenDir) => {
        if (!chosenDir) return;
        try {
          const res = await fetch(`${apiBase}/player/playlists/export`, {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({
              name: pl.name,
              tracks: pl.tracks,
              format: fmt,
              output_dir: chosenDir,
            }),
          });
          const data = await res.json().catch(() => ({}));
          if (res.ok && data.success) {
            showStatus(`Exported "${data.file_name}" (${data.track_count} tracks) to ${chosenDir}`, 'success');
          } else {
            showStatus(data.detail || `Failed to export .${fmt} playlist`, 'error');
          }
        } catch {
          showStatus(`Network error while exporting .${fmt} playlist`, 'error');
        }
      }
    );
  };

  const persistPlaylists = (nextList) => {
    setPlaylists(nextList);
    try {
      localStorage.setItem('aion_player_playlists', JSON.stringify(nextList));
    } catch {}
    fetch(`${apiBase}/player/playlists`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ playlists: nextList }),
    }).catch(() => {});
  };

  // Scan all source directories
  const scanLibrary = async (dirsToScan = sourceDirs) => {
    if (!dirsToScan || dirsToScan.length === 0) {
      setTracks([]);
      return;
    }
    setIsScanning(true);
    try {
      const res = await fetch(`${apiBase}/player/scan`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ paths: dirsToScan }),
      });
      const data = await res.json().catch(() => ({}));
      if (res.ok && data.success) {
        setTracks(data.tracks || []);
      } else {
        showStatus(data.detail || 'Failed to scan music library', 'error');
      }
    } catch {
      showStatus('Failed to connect to library scanner', 'error');
    } finally {
      setIsScanning(false);
    }
  };

  useEffect(() => {
    scanLibrary(sourceDirs);
  }, [sourceDirs]);

  const handleAddSourceDir = () => {
    browseForFolder(sourceDirs[0] || defaultSourceDir, 'Add Music Folder to Player', (chosen) => {
      if (!chosen) return;
      const norm = chosen.trim();
      setSourceDirs((prev) => {
        if (prev.some((d) => d.toLowerCase() === norm.toLowerCase())) {
          showStatus('Folder is already in Player sources', 'info');
          return prev;
        }
        showStatus(`Added source folder: ${norm}`, 'success');
        return [...prev, norm];
      });
    });
  };

  const handleRemoveSourceDir = (dirToRemove) => {
    setSourceDirs((prev) => prev.filter((d) => d !== dirToRemove));
  };

  const toggleFavorite = (filePath) => {
    setFavorites((prev) =>
      prev.includes(filePath) ? prev.filter((p) => p !== filePath) : [...prev, filePath]
    );
  };

  const handleCreatePlaylist = (e) => {
    e.preventDefault();
    const name = newPlaylistName.trim();
    if (!name) return;
    const id = `pl_${Date.now()}`;
    const next = [...playlists, { id, name, tracks: [] }];
    persistPlaylists(next);
    setNewPlaylistName('');
    setActiveCategory('playlist');
    setSelectedGroup(id);
    showStatus(`Created playlist "${name}"`, 'success');
  };

  const handleDeletePlaylist = (plId) => {
    const next = playlists.filter((p) => p.id !== plId);
    persistPlaylists(next);
    if (selectedGroup === plId) setSelectedGroup('');
    showStatus('Playlist deleted', 'info');
  };

  const addTracksToPlaylist = (plId, filePaths) => {
    if (!plId || !Array.isArray(filePaths) || filePaths.length === 0) return;
    let addedCount = 0;
    const next = playlists.map((pl) => {
      if (pl.id !== plId) return pl;
      const existing = new Set(pl.tracks);
      const toAdd = filePaths.filter((p) => !existing.has(p));
      addedCount = toAdd.length;
      return { ...pl, tracks: [...pl.tracks, ...toAdd] };
    });
    if (addedCount > 0) {
      persistPlaylists(next);
      setFinderSelected((prev) => prev.filter((p) => !filePaths.includes(p)));
      showStatus(`Added ${addedCount} song${addedCount === 1 ? '' : 's'} to playlist`, 'success');
    } else {
      showStatus('Selected song(s) are already in this playlist', 'info');
    }
  };

  // Known genres in library (used to smartly recognize genre terms in natural-language search)
  const knownGenreTokens = useMemo(() => {
    const set = new Set();
    tracks.forEach((t) => {
      const g = (t.tags?.genre || '').trim().toLowerCase();
      if (g) {
        set.add(g);
        g.split(/[,/&;|]+/).forEach((part) => {
          const p = part.trim();
          if (p.length >= 2) set.add(p);
        });
      }
    });
    ['pop', 'rock', 'rap', 'hip hop', 'hip-hop', 'indie', 'jazz', 'classical', 'electronic', 'folk', 'metal', 'blues', 'r&b', 'country', 'persian', 'acoustic', 'ambient', 'soundtrack', 'instrumental', 'alternative', 'dance', 'house', 'chill'].forEach((g) => set.add(g));
    return set;
  }, [tracks]);

  const splitMultiTerms = (raw) =>
    String(raw || '')
      .split(/\s*(?:,|;|\band\b|\bor\b|&|\|)\s*/i)
      .map((s) => s.trim().toLowerCase())
      .filter(Boolean);

  // Build sorted dropdown options (with song counts) from the user's library
  const finderDropdownOptions = useMemo(() => {
    const artistMap = new Map();
    const genreMap = new Map();
    const yearMap = new Map();

    tracks.forEach((t) => {
      const artist = (t.tags?.artist || '').trim();
      if (artist && artist.toLowerCase() !== 'unknown artist') {
        artistMap.set(artist, (artistMap.get(artist) || 0) + 1);
      }
      const genre = (t.tags?.genre || '').trim();
      if (genre && genre.toLowerCase() !== 'unknown genre') {
        genreMap.set(genre, (genreMap.get(genre) || 0) + 1);
      }
      const ym = String(t.tags?.year || '').match(/\d{4}/);
      if (ym) {
        yearMap.set(ym[0], (yearMap.get(ym[0]) || 0) + 1);
      }
    });

    const artists = Array.from(artistMap.entries())
      .map(([value, count]) => ({ value, count }))
      .sort((a, b) => a.value.localeCompare(b.value, undefined, { sensitivity: 'base' }));

    const genres = Array.from(genreMap.entries())
      .map(([value, count]) => ({ value, count }))
      .sort((a, b) => b.count - a.count || a.value.localeCompare(b.value));

    const years = Array.from(yearMap.entries())
      .map(([value, count]) => ({ value, count }))
      .sort((a, b) => Number(b.value) - Number(a.value));

    return { artists, genres, years };
  }, [tracks]);

  const toggleFinderValue = (setter, val) => {
    setter((prev) => (prev.includes(val) ? prev.filter((x) => x !== val) : [...prev, val]));
  };

  // Smart Playlist Song Finder matching engine
  const playlistFinderMatches = useMemo(() => {
    if (activeCategory !== 'playlist' || !selectedGroup || !showPlaylistFinder) return [];
    const pl = playlists.find((p) => p.id === selectedGroup);
    const inPlaylistSet = new Set(pl?.tracks || []);

    const artistTerms = finderArtists.map((a) => a.toLowerCase());
    const genreTerms = finderGenres.map((g) => g.toLowerCase());
    const selectedYearList = finderYears.map((y) => String(y).trim());
    const keywordTerms = [];
    let yearSpec = '';

    const rawQ = (finderQuery || '').trim();
    if (rawQ) {
      let remaining = rawQ;

      // 1. Parse explicit prefixes: artist:..., genre:..., year:...
      remaining = remaining.replace(/\b(artist|singer|genre|year)\s*:\s*("([^"]+)"|([^\s]+))/gi, (_, key, _full, quoted, plain) => {
        const val = (quoted || plain || '').trim();
        const k = key.toLowerCase();
        if (k === 'artist' || k === 'singer') artistTerms.push(...splitMultiTerms(val));
        else if (k === 'genre') genreTerms.push(...splitMultiTerms(val));
        else if (k === 'year' && !yearSpec) yearSpec = val;
        return ' ';
      });

      // 2. Parse natural-language artist clause: "... sung by X and Y" or "... by X and Y"
      const byMatch = remaining.match(/\b(?:sung\s+by|performed\s+by|by|from)\s+(.+)$/i);
      if (byMatch) {
        artistTerms.push(...splitMultiTerms(byMatch[1]));
        remaining = remaining.slice(0, byMatch.index).trim();
      }

      // 3. Clean filler words ("songs", "tracks", "music") and split remaining clauses
      const cleaned = remaining
        .replace(/\b(?:songs?|tracks?|music|sung|with|find|show|all|the|of)\b/gi, ' ')
        .trim();
      if (cleaned) {
        const parts = splitMultiTerms(cleaned);
        parts.forEach((p) => {
          if (/^\d{4}(?:\s*-\s*\d{4})?$/.test(p) && !yearSpec) {
            yearSpec = p;
          } else if (knownGenreTokens.has(p)) {
            genreTerms.push(p);
          } else {
            keywordTerms.push(p);
          }
        });
      }
    }

    const hasAnyFilter =
      artistTerms.length > 0 ||
      genreTerms.length > 0 ||
      keywordTerms.length > 0 ||
      selectedYearList.length > 0 ||
      Boolean(yearSpec);
    if (!hasAnyFilter) return [];

    // Parse year or year range from smart query (e.g. "2020" or "2010-2020")
    let yearMin = null;
    let yearMax = null;
    if (yearSpec) {
      const rangeM = yearSpec.match(/^(\d{4})\s*-\s*(\d{4})$/);
      const singleM = yearSpec.match(/^(\d{4})/);
      if (rangeM) {
        yearMin = Math.min(Number(rangeM[1]), Number(rangeM[2]));
        yearMax = Math.max(Number(rangeM[1]), Number(rangeM[2]));
      } else if (singleM) {
        yearMin = Number(singleM[1]);
        yearMax = Number(singleM[1]);
      }
    }

    const dedupArtists = [...new Set(artistTerms)];
    const dedupGenres = [...new Set(genreTerms)];
    const dedupKeywords = [...new Set(keywordTerms)];

    return tracks.filter((t) => {
      if (inPlaylistSet.has(t.file_path)) return false;
      const title = (t.tags?.title || t.file_name || '').toLowerCase();
      const artist = (t.tags?.artist || '').toLowerCase();
      const album = (t.tags?.album || '').toLowerCase();
      const genre = (t.tags?.genre || '').toLowerCase();
      const folder = (t.folder || '').toLowerCase();
      const combined = `${title} ${artist} ${album} ${genre} ${folder}`;

      if (dedupArtists.length > 0) {
        const matchedArtist = dedupArtists.some((a) => artist.includes(a) || title.includes(a));
        if (!matchedArtist) return false;
      }

      if (dedupGenres.length > 0) {
        const matchedGenre = dedupGenres.some((g) => genre.includes(g) || folder.includes(g));
        if (!matchedGenre) return false;
      }

      if (selectedYearList.length > 0 || yearMin !== null) {
        const yMatch = String(t.tags?.year || '').match(/\d{4}/);
        const yStr = yMatch ? yMatch[0] : '';
        const yVal = yStr ? Number(yStr) : null;
        const okSelected = selectedYearList.length > 0 && selectedYearList.includes(yStr);
        const okRange = yearMin !== null && yVal !== null && yVal >= yearMin && yVal <= yearMax;
        if (!okSelected && !okRange) return false;
      }

      if (dedupKeywords.length > 0) {
        const matchedKw = dedupKeywords.some((kw) => combined.includes(kw));
        if (!matchedKw) return false;
      }

      return true;
    });
  }, [
    activeCategory,
    selectedGroup,
    showPlaylistFinder,
    playlists,
    tracks,
    finderQuery,
    finderArtists,
    finderGenres,
    finderYears,
    knownGenreTokens,
  ]);

  const toggleTrackInPlaylist = (plId, filePath) => {
    const next = playlists.map((pl) => {
      if (pl.id !== plId) return pl;
      const exists = pl.tracks.includes(filePath);
      return {
        ...pl,
        tracks: exists ? pl.tracks.filter((p) => p !== filePath) : [...pl.tracks, filePath],
      };
    });
    persistPlaylists(next);
  };

  const GROUPED_CATEGORIES = ['folder', 'artist', 'album', 'genre', 'year', 'playlist'];
  const isDirectoryFullScreen = GROUPED_CATEGORIES.includes(activeCategory) && !selectedGroup;

  // Unified full-screen directory items for Artists, Albums, Genres, Folders, Years & Playlists
  const directoryItems = useMemo(() => {
    if (!GROUPED_CATEGORIES.includes(activeCategory)) return [];

    let arr = [];
    if (activeCategory === 'playlist') {
      const trackMap = new Map(tracks.map((t) => [t.file_path, t]));
      arr = playlists.map((pl) => {
        let coverTrackPath = null;
        for (const p of pl.tracks) {
          const tr = trackMap.get(p);
          if (tr?.tags?.has_cover) {
            coverTrackPath = tr.file_path;
            break;
          }
        }
        return {
          key: pl.id,
          name: pl.name,
          songCount: pl.tracks.length,
          subtitle: `${pl.tracks.length} song${pl.tracks.length === 1 ? '' : 's'}`,
          coverTrackPath,
          isPlaylist: true,
        };
      });
    } else {
      const map = new Map();
      for (const t of tracks) {
        let key = '';
        if (activeCategory === 'artist') key = t.tags?.artist || 'Unknown Artist';
        else if (activeCategory === 'album') key = t.tags?.album || 'Unknown Album';
        else if (activeCategory === 'genre') key = t.tags?.genre || 'Unknown Genre';
        else if (activeCategory === 'folder') key = t.folder_label || t.folder_path;
        else if (activeCategory === 'year') key = t.tags?.year || 'Unknown Year';

        let entry = map.get(key);
        if (!entry) {
          entry = {
            key,
            name: key,
            songCount: 0,
            albums: new Set(),
            artists: new Set(),
            genres: new Set(),
            year: t.tags?.year || '',
            coverTrackPath: null,
          };
          map.set(key, entry);
        }
        entry.songCount += 1;
        if (t.tags?.album && t.tags.album !== 'Unknown Album') entry.albums.add(t.tags.album);
        if (t.tags?.artist && t.tags.artist !== 'Unknown Artist') entry.artists.add(t.tags.artist);
        if (t.tags?.genre && t.tags.genre !== 'Unknown Genre') entry.genres.add(t.tags.genre);
        if (!entry.year && t.tags?.year) entry.year = t.tags.year;
        if (!entry.coverTrackPath && t.tags?.has_cover) entry.coverTrackPath = t.file_path;
      }

      arr = Array.from(map.values()).map((e) => {
        let subtitle = `${e.songCount} song${e.songCount === 1 ? '' : 's'}`;
        if (activeCategory === 'artist' && e.albums.size > 0) {
          subtitle += ` · ${e.albums.size} album${e.albums.size === 1 ? '' : 's'}`;
        } else if (activeCategory === 'album') {
          const firstArtist = Array.from(e.artists)[0] || '';
          subtitle = [firstArtist, e.year, subtitle].filter(Boolean).join(' · ');
        } else if (activeCategory === 'genre' && e.artists.size > 0) {
          subtitle += ` · ${e.artists.size} artist${e.artists.size === 1 ? '' : 's'}`;
        } else if (activeCategory === 'folder' && e.artists.size > 0) {
          subtitle += ` · ${e.artists.size} artist${e.artists.size === 1 ? '' : 's'}`;
        }
        return {
          key: e.key,
          name: e.name,
          songCount: e.songCount,
          albumCount: e.albums.size,
          genres: Array.from(e.genres),
          subtitle,
          coverTrackPath: e.coverTrackPath,
        };
      });
    }

    const q = searchQuery.trim().toLowerCase();
    if (isDirectoryFullScreen && q) {
      arr = arr.filter((item) => item.name.toLowerCase().includes(q) || (item.subtitle || '').toLowerCase().includes(q));
    }

    const dir = artistSortDir === 'desc' ? -1 : 1;
    if (artistSortBy === 'songs') {
      arr.sort((a, b) => ((a.songCount - b.songCount) * dir) || a.name.localeCompare(b.name, undefined, { sensitivity: 'base' }));
    } else if (artistSortBy === 'albums' && activeCategory === 'artist') {
      arr.sort((a, b) => (((a.albumCount || 0) - (b.albumCount || 0)) * dir) || a.name.localeCompare(b.name, undefined, { sensitivity: 'base' }));
    } else if (activeCategory === 'year') {
      arr.sort((a, b) => a.name.localeCompare(b.name, undefined, { numeric: true }) * dir);
    } else {
      arr.sort((a, b) => a.name.localeCompare(b.name, undefined, { sensitivity: 'base' }) * dir);
    }
    return arr;
  }, [tracks, activeCategory, playlists, searchQuery, isDirectoryFullScreen, artistSortBy, artistSortDir]);

  // Albums for the currently opened Artist Page
  const selectedArtistAlbums = useMemo(() => {
    if (activeCategory !== 'artist' || !selectedGroup) return [];
    const map = new Map();
    for (const t of tracks) {
      if ((t.tags?.artist || 'Unknown Artist') !== selectedGroup) continue;
      const alb = t.tags?.album || 'Unknown Album';
      let entry = map.get(alb);
      if (!entry) {
        entry = { name: alb, year: t.tags?.year || '', count: 0, coverTrackPath: null };
        map.set(alb, entry);
      }
      entry.count += 1;
      if (!entry.year && t.tags?.year) entry.year = t.tags.year;
      if (!entry.coverTrackPath && t.tags?.has_cover) entry.coverTrackPath = t.file_path;
    }
    return Array.from(map.values()).sort((a, b) => (b.year || '').localeCompare(a.year || '') || a.name.localeCompare(b.name));
  }, [tracks, activeCategory, selectedGroup]);

  const jumpToAlbumFromArtist = (albumName, artistName = '') => {
    if (!albumName) return;
    setAlbumOriginArtist(artistName || (activeCategory === 'artist' ? selectedGroup : ''));
    setActiveCategory('album');
    setSelectedGroup(albumName);
    setSearchQuery('');
  };

  const handleSelectCategory = (catId) => {
    setActiveCategory(catId);
    setAlbumOriginArtist('');
    setSearchQuery('');
    setSelectedGroup('');
  };

  // Filtered & sorted tracks
  const visibleTracks = useMemo(() => {
    let list = tracks;

    if (activeCategory === 'favorites') {
      const favSet = new Set(favorites);
      list = list.filter((t) => favSet.has(t.file_path));
    } else if (activeCategory === 'playlist') {
      const pl = playlists.find((p) => p.id === selectedGroup);
      if (pl) {
        const trackMap = new Map(tracks.map((t) => [t.file_path, t]));
        list = pl.tracks.map((p) => trackMap.get(p)).filter(Boolean);
      } else {
        list = [];
      }
    } else if (selectedGroup) {
      list = list.filter((t) => {
        if (activeCategory === 'folder') return (t.folder_label || t.folder_path) === selectedGroup;
        if (activeCategory === 'artist') return (t.tags?.artist || 'Unknown Artist') === selectedGroup;
        if (activeCategory === 'album') return (t.tags?.album || 'Unknown Album') === selectedGroup;
        if (activeCategory === 'genre') return (t.tags?.genre || 'Unknown Genre') === selectedGroup;
        if (activeCategory === 'year') return (t.tags?.year || 'Unknown Year') === selectedGroup;
        return true;
      });
    }

    const q = searchQuery.trim().toLowerCase();
    if (q) {
      list = list.filter((t) => {
        const hay = `${t.tags?.title || ''} ${t.tags?.artist || ''} ${t.tags?.album || ''} ${t.tags?.genre || ''} ${t.folder_label || ''}`.toLowerCase();
        return hay.includes(q);
      });
    }

    const sorted = [...list];
    const dir = trackSortDir === 'desc' ? -1 : 1;
    const cmpText = (x, y) => String(x || '').localeCompare(String(y || ''), undefined, { sensitivity: 'base' }) * dir;

    if (activeCategory === 'recent' || sortBy === 'recent') {
      sorted.sort((a, b) => ((a.mtime || 0) - (b.mtime || 0)) * dir);
    } else if (sortBy === 'artist') {
      sorted.sort((a, b) => cmpText(a.tags?.artist, b.tags?.artist) || cmpText(a.tags?.title, b.tags?.title));
    } else if (sortBy === 'album') {
      sorted.sort((a, b) => cmpText(a.tags?.album, b.tags?.album) || cmpText(a.tags?.title, b.tags?.title));
    } else if (sortBy === 'genre') {
      sorted.sort((a, b) => cmpText(a.tags?.genre, b.tags?.genre) || cmpText(a.tags?.title, b.tags?.title));
    } else if (sortBy === 'year') {
      sorted.sort((a, b) => String(a.tags?.year || '').localeCompare(String(b.tags?.year || ''), undefined, { numeric: true }) * dir);
    } else if (sortBy === 'duration') {
      sorted.sort((a, b) => ((a.duration || 0) - (b.duration || 0)) * dir);
    } else if (sortBy === 'title' || activeCategory !== 'playlist') {
      sorted.sort((a, b) => cmpText(a.tags?.title || a.file_name, b.tags?.title || b.file_name));
    }
    return sorted;
  }, [tracks, activeCategory, selectedGroup, searchQuery, sortBy, trackSortDir, favorites, playlists]);

  // Resolve full track object for currently playing file
  const nowPlayingTrack = useMemo(() => {
    if (!playingFile) return null;
    return tracks.find((t) => t.file_path === playingFile.file_path) || playingFile;
  }, [playingFile, tracks]);

  // Lyrics for currently playing track (embedded or freshly fetched)
  const nowSyncedLrc = useMemo(() => {
    if (!nowPlayingTrack) return '';
    const fetched = fetchedLyricsMap[nowPlayingTrack.file_path];
    return fetched?.synced_lyrics || nowPlayingTrack.tags?.synced_lyrics || '';
  }, [nowPlayingTrack, fetchedLyricsMap]);

  const nowPlainLyrics = useMemo(() => {
    if (!nowPlayingTrack) return '';
    const fetched = fetchedLyricsMap[nowPlayingTrack.file_path];
    return fetched?.plain_lyrics || nowPlayingTrack.tags?.lyrics || '';
  }, [nowPlayingTrack, fetchedLyricsMap]);

  const parsedNowLyrics = useMemo(() => parseLrcText(nowSyncedLrc), [nowSyncedLrc]);

  const activeLyricIndex = useMemo(() => {
    if (parsedNowLyrics.length === 0) return -1;
    let idx = -1;
    for (let i = 0; i < parsedNowLyrics.length; i++) {
      if (audioCurrentTime + 0.2 >= parsedNowLyrics[i].seconds) {
        idx = i;
      } else {
        break;
      }
    }
    return idx;
  }, [parsedNowLyrics, audioCurrentTime]);

  // Smooth auto-scroll to active synced lyric line
  useEffect(() => {
    if (activeLyricRef.current) {
      activeLyricRef.current.scrollIntoView({ behavior: 'smooth', block: 'center' });
    }
  }, [activeLyricIndex]);

  const handleFindNowPlayingLyrics = async () => {
    if (!nowPlayingTrack) return;
    setIsFindingNowLyrics(true);
    try {
      const res = await fetch(`${apiBase}/lyrics/search`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          file_path: nowPlayingTrack.file_path,
          title: nowPlayingTrack.tags?.title || '',
          artist: nowPlayingTrack.tags?.artist || '',
          album: nowPlayingTrack.tags?.album || '',
          duration: nowPlayingTrack.duration || null,
          limit: 5,
        }),
      });
      const data = await res.json().catch(() => ({}));
      if (res.ok && data.success && data.candidates?.length > 0) {
        const best = data.candidates[0];
        const nextLyrics = best.plain_lyrics || nowPlayingTrack.tags?.lyrics || '';
        const nextSynced = best.synced_lyrics || nowPlayingTrack.tags?.synced_lyrics || '';

        // Immediately show in UI & sync to bottom player bar / Now Playing sheet
        setFetchedLyricsMap((prev) => ({
          ...prev,
          [nowPlayingTrack.file_path]: {
            synced_lyrics: nextSynced,
            plain_lyrics: nextLyrics,
            source: best.source,
            saved: false,
          },
        }));
        if (onTrackUpdated) {
          onTrackUpdated(nowPlayingTrack.file_path, {
            lyrics: nextLyrics,
            synced_lyrics: nextSynced,
          });
        }

        // Automatically embed permanently into the audio file (with 1 brief retry if stream handle is closing)
        const merged = {
          ...(nowPlayingTrack.tags || {}),
          lyrics: nextLyrics,
          synced_lyrics: nextSynced,
        };
        const attemptSave = async () => {
          const saveRes = await fetch(`${apiBase}/write-tags`, {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({
              file_path: nowPlayingTrack.file_path,
              metadata: merged,
              cover_url: null,
              organize: false,
            }),
          });
          const saveData = await saveRes.json().catch(() => ({}));
          return saveRes.ok && saveData.success;
        };

        let embeddedOk = false;
        try {
          embeddedOk = await attemptSave();
          if (!embeddedOk) {
            await new Promise((r) => setTimeout(r, 300));
            embeddedOk = await attemptSave();
          }
        } catch {
          embeddedOk = false;
        }

        if (embeddedOk) {
          setTracks((prev) =>
            prev.map((t) =>
              t.file_path === nowPlayingTrack.file_path
                ? { ...t, tags: { ...t.tags, lyrics: nextLyrics, synced_lyrics: nextSynced } }
                : t
            )
          );
          setFetchedLyricsMap((prev) => {
            const next = { ...prev };
            delete next[nowPlayingTrack.file_path];
            return next;
          });
          showStatus(
            `Found & permanently embedded ${best.has_synced ? 'synced LRC' : 'plain'} lyrics (${best.source})!`,
            'success'
          );
        } else {
          showStatus(
            `Loaded ${best.has_synced ? 'synced LRC' : 'plain'} lyrics (${best.source}), but could not write to file right now — click Retry Save.`,
            'warning'
          );
        }
      } else {
        showStatus('No lyrics found for this song.', 'warning');
      }
    } catch {
      showStatus('Failed to search lyrics', 'error');
    } finally {
      setIsFindingNowLyrics(false);
    }
  };

  const handleSaveFetchedLyricsToFile = async () => {
    if (!nowPlayingTrack) return;
    const fetched = fetchedLyricsMap[nowPlayingTrack.file_path];
    if (!fetched) return;
    setIsSavingNowLyrics(true);
    try {
      const merged = {
        ...(nowPlayingTrack.tags || {}),
        lyrics: fetched.plain_lyrics || nowPlayingTrack.tags?.lyrics || '',
        synced_lyrics: fetched.synced_lyrics || nowPlayingTrack.tags?.synced_lyrics || '',
      };
      const res = await fetch(`${apiBase}/write-tags`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          file_path: nowPlayingTrack.file_path,
          metadata: merged,
          cover_url: null,
          organize: false,
        }),
      });
      const data = await res.json().catch(() => ({}));
      if (res.ok && data.success) {
        setTracks((prev) =>
          prev.map((t) =>
            t.file_path === nowPlayingTrack.file_path
              ? { ...t, tags: { ...t.tags, lyrics: merged.lyrics, synced_lyrics: merged.synced_lyrics } }
              : t
          )
        );
        if (onTrackUpdated) {
          onTrackUpdated(nowPlayingTrack.file_path, {
            lyrics: merged.lyrics,
            synced_lyrics: merged.synced_lyrics,
          });
        }
        setFetchedLyricsMap((prev) => {
          const next = { ...prev };
          delete next[nowPlayingTrack.file_path];
          return next;
        });
        showStatus('Lyrics embedded into audio file!', 'success');
      } else {
        showStatus(data.detail || 'Could not embed lyrics (file may be in use)', 'error');
      }
    } catch {
      showStatus('Failed to save lyrics to file', 'error');
    } finally {
      setIsSavingNowLyrics(false);
    }
  };

  const handleFixTrackMetadata = async (track) => {
    if (!track?.file_path || fixingTrackPath) return;
    const label = track.tags?.title || track.file_name;
    setFixingTrackPath(track.file_path);
    showStatus(`Fixing metadata for "${label}" from official sites...`, 'info', 0);
    try {
      const attemptFix = async () => {
        const res = await fetch(`${apiBase}/resolve-and-embed`, {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({
            file_paths: [track.file_path],
            resolver_mode: 'official',
            fallback_to_pipeline: true,
            min_confidence: 45.0,
            organize: false,
            fix_metadata: true,
            fix_cover: true,
            fix_lyrics: true,
          }),
        });
        const data = await res.json().catch(() => ({}));
        return { ok: res.ok && data.embedded > 0, data };
      };

      let result = await attemptFix();
      if (!result.ok) {
        await new Promise((r) => setTimeout(r, 300));
        result = await attemptFix();
      }

      if (result.ok) {
        const r0 = (result.data.results && result.data.results[0]) || {};
        const updatedTags = {
          title: r0.title || track.tags?.title,
          artist: r0.artist || track.tags?.artist,
          album: r0.album || track.tags?.album,
          year: r0.year || track.tags?.year,
          genre: r0.genre || track.tags?.genre,
          has_cover: r0.has_cover !== null && r0.has_cover !== undefined ? r0.has_cover : track.tags?.has_cover,
          lyrics: r0.lyrics || track.tags?.lyrics || '',
          synced_lyrics: r0.synced_lyrics || track.tags?.synced_lyrics || '',
        };
        setTracks((prev) =>
          prev.map((t) =>
            t.file_path === track.file_path
              ? { ...t, tags: { ...t.tags, ...updatedTags } }
              : t
          )
        );
        setCoverBustMap((prev) => ({ ...prev, [track.file_path]: Date.now() }));
        if (onTrackUpdated) {
          onTrackUpdated(track.file_path, updatedTags);
        }
        const srcText = r0.sources_used?.length ? ` (${r0.sources_used.join(', ')})` : '';
        showStatus(`Fixed & embedded metadata for "${r0.title || label}"${srcText}!`, 'success');
      } else {
        const errMsg = result.data?.results?.[0]?.error || result.data?.detail || 'No confident official match found';
        showStatus(`Could not auto-fix "${label}": ${errMsg}`, 'warning');
      }
    } catch {
      showStatus('Failed to connect to metadata resolver', 'error');
    } finally {
      setFixingTrackPath('');
    }
  };

  const handleDeleteTrackFromDisk = async (track) => {
    if (!track?.file_path) return;
    const label = track.tags?.title || track.file_name;
    if (!window.confirm(`Permanently delete "${label}" (${track.file_name}) from disk? This cannot be undone.`)) {
      return;
    }
    try {
      if (playingFile?.file_path === track.file_path && onStopPlayback) {
        onStopPlayback();
        await new Promise((r) => setTimeout(r, 150));
      }
      const res = await fetch(`${apiBase}/delete-files`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ file_paths: [track.file_path] }),
      });
      const data = await res.json().catch(() => ({}));
      if (res.ok && data.deleted_count > 0) {
        setTracks((prev) => prev.filter((t) => t.file_path !== track.file_path));
        setFavorites((prev) => prev.filter((p) => p !== track.file_path));
        const updatedPlaylists = playlists.map((pl) => ({
          ...pl,
          tracks: pl.tracks.filter((p) => p !== track.file_path),
        }));
        if (updatedPlaylists.some((pl, i) => pl.tracks.length !== playlists[i].tracks.length)) {
          persistPlaylists(updatedPlaylists);
        }
        showStatus(`Deleted "${label}" from disk`, 'success');
      } else {
        showStatus(data.detail || 'Could not delete file from disk', 'error');
      }
    } catch {
      showStatus('Failed to delete file from disk', 'error');
    }
  };

  const toggleSelectTrack = (filePath) => {
    setSelectedPaths((prev) =>
      prev.includes(filePath) ? prev.filter((p) => p !== filePath) : [...prev, filePath]
    );
  };

  const toggleSelectAllVisible = () => {
    if (visibleTracks.length === 0) return;
    const allSelected = visibleTracks.every((t) => selectedPaths.includes(t.file_path));
    if (allSelected) {
      setSelectedPaths([]);
    } else {
      setSelectedPaths(visibleTracks.map((t) => t.file_path));
    }
  };

  const handleBatchFixMetadataSelected = async () => {
    if (selectedPaths.length === 0 || isBatchPlayerBusy) return;
    const targets = [...selectedPaths];
    setIsBatchPlayerBusy(true);
    showStatus(`Fixing metadata for ${targets.length} selected song(s)...`, 'info', 0);

    if (playingFile && targets.includes(playingFile.file_path) && onStopPlayback) {
      onStopPlayback();
      await new Promise((r) => setTimeout(r, 150));
    }

    let fixedCount = 0;
    let skippedCount = 0;
    let cursor = 0;
    const CONCURRENCY = 3;

    const worker = async () => {
      while (cursor < targets.length) {
        const fp = targets[cursor++];
        if (!fp) break;
        try {
          const res = await fetch(`${apiBase}/resolve-and-embed`, {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({
              file_paths: [fp],
              resolver_mode: 'official',
              fallback_to_pipeline: false,
              min_confidence: 50.0,
              organize: false,
              fix_metadata: true,
              fix_cover: true,
              fix_lyrics: true,
            }),
          });
          const data = await res.json().catch(() => ({}));
          const r0 = (data.results && data.results[0]) || {};
          if (res.ok && data.embedded > 0) {
            fixedCount++;
            setTracks((prev) =>
              prev.map((t) =>
                t.file_path === fp
                  ? {
                      ...t,
                      tags: {
                        ...(t.tags || {}),
                        title: r0.title || t.tags?.title,
                        artist: r0.artist || t.tags?.artist,
                        album: r0.album || t.tags?.album,
                        year: r0.year || t.tags?.year,
                        genre: r0.genre || t.tags?.genre,
                        has_cover: r0.has_cover ?? t.tags?.has_cover,
                        lyrics: r0.lyrics || t.tags?.lyrics,
                        synced_lyrics: r0.synced_lyrics || t.tags?.synced_lyrics,
                      },
                    }
                  : t
              )
            );
            setCoverBustMap((prev) => ({ ...prev, [fp]: Date.now() }));
            if (onTrackUpdated) {
              onTrackUpdated(fp, {
                title: r0.title || undefined,
                artist: r0.artist || undefined,
                album: r0.album || undefined,
                year: r0.year || undefined,
                genre: r0.genre || undefined,
                has_cover: r0.has_cover ?? undefined,
                lyrics: r0.lyrics || undefined,
                synced_lyrics: r0.synced_lyrics || undefined,
              });
            }
          } else {
            skippedCount++;
          }
        } catch {
          skippedCount++;
        }
      }
    };

    await Promise.all(Array.from({ length: Math.min(CONCURRENCY, targets.length) }, () => worker()));
    setIsBatchPlayerBusy(false);
    setSelectedPaths([]);
    if (fixedCount > 0) {
      showStatus(
        `Fixed metadata for ${fixedCount} song(s)` + (skippedCount > 0 ? ` (${skippedCount} skipped)` : ''),
        'success'
      );
    } else {
      showStatus('No confident official matches found for the selected songs.', 'warning');
    }
  };

  const openQuickTagEditor = (track) => {
    if (!track?.file_path) return;
    const t = track.tags || {};
    setEditingTrack(track);
    setEditDraft({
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
  };

  const openBatchTagEditor = () => {
    if (selectedPaths.length === 0) return;
    const selectedSet = new Set(selectedPaths);
    const chosen = tracks.filter((t) => selectedSet.has(t.file_path));
    const fields = ['artist', 'album', 'album_artist', 'genre', 'year', 'disc_number'];
    const initialDraft = {};
    const placeholders = {};
    fields.forEach((f) => {
      const vals = [...new Set(chosen.map((t) => String(t.tags?.[f] || '').trim()))];
      if (vals.length === 1 && vals[0]) {
        initialDraft[f] = '';
        placeholders[f] = `Current (all): ${vals[0]}`;
      } else if (vals.length > 1) {
        initialDraft[f] = '';
        placeholders[f] = '<Multiple values — leave empty to keep>';
      } else {
        initialDraft[f] = '';
        placeholders[f] = 'Leave empty to keep unchanged';
      }
    });
    setBatchTagDraft(initialDraft);
    setBatchTagPlaceholders(placeholders);
    setShowBatchTagModal(true);
  };

  const handleSaveBatchTagPatch = async () => {
    if (selectedPaths.length === 0 || isSavingBatchTags) return;
    const patch = {};
    Object.entries(batchTagDraft || {}).forEach(([k, v]) => {
      if (typeof v === 'string' && v.trim() !== '') {
        patch[k] = v.trim();
      }
    });
    if (Object.keys(patch).length === 0) {
      showStatus('Enter at least one field to update across selected songs.', 'warning');
      return;
    }

    setIsSavingBatchTags(true);
    try {
      const res = await fetch(`${apiBase}/batch-patch-tags`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          file_paths: selectedPaths,
          patch,
        }),
      });
      const data = await res.json().catch(() => ({}));
      if (res.ok && data.updated_count > 0) {
        const updatedSet = new Set(data.updated_paths || []);
        setTracks((prev) =>
          prev.map((t) =>
            updatedSet.has(t.file_path)
              ? { ...t, tags: { ...(t.tags || {}), ...patch } }
              : t
          )
        );
        if (onTrackUpdated) {
          (data.updated_paths || []).forEach((fp) => onTrackUpdated(fp, patch));
        }
        setShowBatchTagModal(false);
        setSelectedPaths([]);
        showStatus(
          `Updated metadata on ${data.updated_count} song(s)` +
            (data.failed_count > 0 ? ` (${data.failed_count} failed)` : ''),
          data.failed_count > 0 ? 'warning' : 'success'
        );
      } else {
        showStatus(data.detail || 'Could not update selected songs', 'error');
      }
    } catch {
      showStatus('Network error while batch-updating tags', 'error');
    } finally {
      setIsSavingBatchTags(false);
    }
  };

  const handleSaveQuickTrackEdit = async () => {
    if (!editingTrack || !editDraft || isSavingTrackEdit) return;
    setIsSavingTrackEdit(true);
    try {
      const merged = { ...(editingTrack.tags || {}), ...editDraft };
      const res = await fetch(`${apiBase}/write-tags`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          file_path: editingTrack.file_path,
          metadata: merged,
          cover_url: null,
          organize: false,
        }),
      });
      const data = await res.json().catch(() => ({}));
      if (res.ok && data.success) {
        setTracks((prev) =>
          prev.map((t) =>
            t.file_path === editingTrack.file_path
              ? { ...t, tags: { ...t.tags, ...merged } }
              : t
          )
        );
        if (onTrackUpdated) {
          onTrackUpdated(editingTrack.file_path, merged);
        }
        setEditingTrack(null);
        setEditDraft(null);
        showStatus(`Saved tags for "${merged.title || editingTrack.file_name}"`, 'success');
      } else {
        showStatus(data.detail || 'Could not save tags right now', 'error');
      }
    } catch {
      showStatus('Network error while saving tags', 'error');
    } finally {
      setIsSavingTrackEdit(false);
    }
  };

  const handleMoveTracks = (pathsToMove) => {
    if (!Array.isArray(pathsToMove) || pathsToMove.length === 0 || isBatchPlayerBusy) return;
    browseForFolder(
      sourceDirs[0] || defaultSourceDir || '',
      `Move ${pathsToMove.length} Song(s) To Folder`,
      async (chosenDir) => {
        if (!chosenDir) return;
        setIsBatchPlayerBusy(true);
        showStatus(`Moving ${pathsToMove.length} song(s) to ${chosenDir}...`, 'info', 0);
        try {
          if (playingFile && pathsToMove.includes(playingFile.file_path) && onStopPlayback) {
            onStopPlayback();
            await new Promise((r) => setTimeout(r, 150));
          }
          const res = await fetch(`${apiBase}/move-files`, {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({
              file_paths: pathsToMove,
              destination_dir: chosenDir,
            }),
          });
          const data = await res.json().catch(() => ({}));
          if (res.ok && data.moved_count > 0) {
            const pathMap = new Map((data.moved || []).map((m) => [m.old_path, m.new_path]));
            const normChosen = chosenDir.replace(/[\\/]+$/, '').toLowerCase();
            const isInsideSource = sourceDirs.some((d) =>
              normChosen.startsWith(d.replace(/[\\/]+$/, '').toLowerCase())
            );
            const newFolderName = chosenDir.replace(/[\\/]+$/, '').split(/[\\/]/).pop() || chosenDir;

            setTracks((prev) =>
              isInsideSource
                ? prev.map((t) => {
                    const np = pathMap.get(t.file_path);
                    if (!np) return t;
                    return {
                      ...t,
                      file_path: np,
                      file_name: np.split(/[\\/]/).pop() || t.file_name,
                      folder: newFolderName,
                    };
                  })
                : prev.filter((t) => !pathMap.has(t.file_path))
            );
            setFavorites((prev) => prev.map((p) => pathMap.get(p) || p));
            const updatedPlaylists = playlists.map((pl) => ({
              ...pl,
              tracks: pl.tracks.map((p) => pathMap.get(p) || p),
            }));
            persistPlaylists(updatedPlaylists);
            setSelectedPaths((prev) => prev.filter((p) => !pathMap.has(p)));
            showStatus(
              `Moved ${data.moved_count} song(s) to ${chosenDir}` +
                (data.failed?.length ? ` (${data.failed.length} failed)` : ''),
              data.failed?.length ? 'warning' : 'success'
            );
          } else {
            showStatus(data.detail || data.failed?.[0]?.error || 'Could not move song(s)', 'error');
          }
        } catch {
          showStatus('Failed to move song(s)', 'error');
        } finally {
          setIsBatchPlayerBusy(false);
        }
      }
    );
  };

  const handleBatchDeleteSelected = async () => {
    if (selectedPaths.length === 0 || isBatchPlayerBusy) return;
    const targets = [...selectedPaths];
    if (!window.confirm(`Permanently delete ${targets.length} selected song(s) from disk? This cannot be undone.`)) {
      return;
    }
    setIsBatchPlayerBusy(true);
    try {
      if (playingFile && targets.includes(playingFile.file_path) && onStopPlayback) {
        onStopPlayback();
        await new Promise((r) => setTimeout(r, 150));
      }
      const res = await fetch(`${apiBase}/delete-files`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ file_paths: targets }),
      });
      const data = await res.json().catch(() => ({}));
      if (res.ok && data.deleted_count > 0) {
        const deletedSet = new Set(targets);
        setTracks((prev) => prev.filter((t) => !deletedSet.has(t.file_path)));
        setFavorites((prev) => prev.filter((p) => !deletedSet.has(p)));
        const updatedPlaylists = playlists.map((pl) => ({
          ...pl,
          tracks: pl.tracks.filter((p) => !deletedSet.has(p)),
        }));
        persistPlaylists(updatedPlaylists);
        setSelectedPaths([]);
        showStatus(`Deleted ${data.deleted_count} song(s) from disk`, 'success');
      } else {
        showStatus(data.detail || 'Could not delete selected files', 'error');
      }
    } catch {
      showStatus('Failed to delete selected files', 'error');
    } finally {
      setIsBatchPlayerBusy(false);
    }
  };

  const triggerJumpToPlaying = () => {
    if (!playingFile?.file_path) return;
    const isVisibleNow = visibleTracks.some((t) => t.file_path === playingFile.file_path);
    if (!isVisibleNow) {
      setActiveCategory('all');
      setSelectedGroup('');
      setSearchQuery('');
    }
    setPendingScrollToPlaying(true);
  };

  useEffect(() => {
    if (jumpToPlayingSignal > 0 && playingFile?.file_path) {
      triggerJumpToPlaying();
    }
  }, [jumpToPlayingSignal]);

  useEffect(() => {
    if (!pendingScrollToPlaying || !playingFile?.file_path) return;
    const timer = setTimeout(() => {
      if (playingRowRef.current) {
        playingRowRef.current.scrollIntoView({ behavior: 'smooth', block: 'center' });
        setJumpFlashPath(playingFile.file_path);
        setTimeout(() => setJumpFlashPath(''), 1400);
      }
      setPendingScrollToPlaying(false);
    }, 80);
    return () => clearTimeout(timer);
  }, [pendingScrollToPlaying, visibleTracks, playingFile?.file_path]);

  const handlePlayAll = (shuffleStart = false) => {
    if (visibleTracks.length === 0) return;
    if (shuffleStart && !playerShuffle) {
      onToggleShuffle();
    }
    const idx = shuffleStart ? Math.floor(Math.random() * visibleTracks.length) : 0;
    onPlayTrack(visibleTracks[idx], visibleTracks);
  };

  const coverUrlFor = (track) => {
    if (!track?.tags?.has_cover || !track?.file_path) return null;
    const bust = coverBustMap[track.file_path];
    return `${apiBase}/cover?path=${encodeURIComponent(track.file_path)}${bust ? `&v=${bust}` : ''}`;
  };

  const activeCategoryMeta = CATEGORIES.find((c) => c.id === activeCategory) || CATEGORIES[0];
  const ActiveCategoryIcon = activeCategoryMeta.icon;
  const selectedGroupInfo = useMemo(
    () => (selectedGroup ? directoryItems.find((item) => item.key === selectedGroup) : null),
    [selectedGroup, directoryItems]
  );

  return (
    <div className={`music-player-workspace ${isDirectoryFullScreen ? 'artists-fullscreen' : ''}`}>
      {/* LEFT SIDEBAR: Source Folders + Categories + Playlists */}
      <aside className="mp-sidebar">
        <div className="mp-section">
          <div className="mp-section-header">
            <span>Music Sources</span>
            <div className="flex gap-1">
              <button
                type="button"
                className="btn-xs"
                onClick={handleAddSourceDir}
                title="Add another folder to the Music Player library"
              >
                <FolderPlus size={12} /> Add
              </button>
              <button
                type="button"
                className="btn-xs"
                onClick={() => scanLibrary(sourceDirs)}
                disabled={isScanning}
                title="Rescan all source folders"
              >
                <RefreshCw size={12} className={isScanning ? 'animate-spin' : ''} />
              </button>
            </div>
          </div>
          <div className="mp-dir-list">
            {sourceDirs.length === 0 ? (
              <span className="text-xxs text-muted">No folders added yet. Click Add.</span>
            ) : (
              sourceDirs.map((dir) => (
                <div key={dir} className="mp-dir-chip" title={dir}>
                  <FolderOpen size={11} style={{ flexShrink: 0, color: 'var(--accent-cyan)' }} />
                  <span className="truncate flex-1">{dir.split(/[/\\]/).filter(Boolean).pop() || dir}</span>
                  <button
                    type="button"
                    className="mp-dir-remove"
                    onClick={() => handleRemoveSourceDir(dir)}
                    title="Remove folder from player sources"
                  >
                    <X size={11} />
                  </button>
                </div>
              ))
            )}
          </div>
        </div>

        <div className="mp-section">
          <div className="mp-section-header">
            <span>Browse By</span>
            <span className="text-xxs text-muted">{tracks.length} songs</span>
          </div>
          <div className="mp-cat-list">
            {CATEGORIES.map((cat) => {
              const Icon = cat.icon;
              const isActive = activeCategory === cat.id;
              return (
                <button
                  key={cat.id}
                  type="button"
                  className={`mp-cat-btn ${isActive ? 'active' : ''}`}
                  onClick={() => handleSelectCategory(cat.id)}
                >
                  <Icon size={14} />
                  <span className="flex-1 text-left">{cat.label}</span>
                  {cat.id === 'favorites' && favorites.length > 0 && (
                    <span className="mp-count-pill">{favorites.length}</span>
                  )}
                  {cat.id === 'playlist' && playlists.length > 0 && (
                    <span className="mp-count-pill">{playlists.length}</span>
                  )}
                </button>
              );
            })}
          </div>
        </div>
      </aside>

      {/* CENTER: Full-Screen Category Directory Grid OR Detail Page OR Standard Track List */}
      <div className="mp-center">
        {isDirectoryFullScreen ? (
          <>
            <div className="mp-toolbar">
              <span className="text-sm font-semibold text-primary flex items-center gap-2">
                <ActiveCategoryIcon size={15} />
                {activeCategoryMeta.label} <span className="mp-count-pill">{directoryItems.length}</span>
              </span>
              <div className="mp-search-wrap">
                <Search size={14} className="text-muted" />
                <input
                  type="text"
                  className="mp-search-input"
                  placeholder={`Search ${activeCategoryMeta.label.toLowerCase()}...`}
                  value={searchQuery}
                  onChange={(e) => setSearchQuery(e.target.value)}
                />
                {searchQuery && (
                  <button type="button" className="mp-dir-remove" onClick={() => setSearchQuery('')}>
                    <X size={12} />
                  </button>
                )}
              </div>
              <select
                className="detail-input text-xs"
                style={{ width: 'auto', padding: '0.35rem 0.55rem' }}
                value={artistSortBy}
                onChange={(e) => {
                  const val = e.target.value;
                  setArtistSortBy(val);
                  if (val === 'songs' || val === 'albums') setArtistSortDir('desc');
                  else setArtistSortDir(activeCategory === 'year' ? 'desc' : 'asc');
                }}
              >
                <option value="name">{activeCategory === 'year' ? 'Sort: Year' : 'Sort: Name'}</option>
                <option value="songs">Sort: Song Count</option>
                {activeCategory === 'artist' && <option value="albums">Sort: Album Count</option>}
              </select>
              <button
                type="button"
                className="btn-xs font-mono"
                style={{ padding: '0.36rem 0.55rem' }}
                onClick={() => setArtistSortDir((d) => (d === 'asc' ? 'desc' : 'asc'))}
                title={artistSortDir === 'asc' ? 'Ascending (click for Z–A / High–Low)' : 'Descending (click for A–Z / Low–High)'}
              >
                {artistSortBy === 'name' && activeCategory !== 'year'
                  ? (artistSortDir === 'asc' ? 'A→Z' : 'Z→A')
                  : (artistSortDir === 'asc' ? '↑ Low–High' : '↓ High–Low')}
              </button>
              {activeCategory === 'playlist' && (
                <form className="flex items-center gap-1" onSubmit={handleCreatePlaylist}>
                  <input
                    type="text"
                    className="detail-input text-xs"
                    style={{ width: '165px', padding: '0.34rem 0.55rem' }}
                    placeholder="New playlist name..."
                    value={newPlaylistName}
                    onChange={(e) => setNewPlaylistName(e.target.value)}
                  />
                  <button type="submit" className="btn-primary text-xs" style={{ padding: '0.36rem 0.65rem' }}>
                    <Plus size={13} /> Add Playlist
                  </button>
                </form>
              )}
            </div>

            <div className="mp-artists-grid">
              {isScanning ? (
                <div className="text-center p-4 text-muted" style={{ gridColumn: '1 / -1' }}>
                  <RefreshCw size={26} className="animate-spin mx-auto mb-2" />
                  <p className="text-xs">Scanning your music folders...</p>
                </div>
              ) : directoryItems.length === 0 ? (
                <div className="text-center p-4 text-muted" style={{ gridColumn: '1 / -1' }}>
                  <ActiveCategoryIcon size={34} className="mx-auto mb-2 opacity-60" />
                  <p className="text-xs">
                    {activeCategory === 'playlist'
                      ? 'No playlists yet. Type a name above and click Add Playlist.'
                      : `No ${activeCategoryMeta.label.toLowerCase()} found.`}
                  </p>
                </div>
              ) : (
                directoryItems.map((item) => (
                  <div
                    key={item.key}
                    role="button"
                    tabIndex={0}
                    className="mp-artist-card"
                    onClick={() => {
                      setSelectedGroup(item.key);
                      setSearchQuery('');
                    }}
                    onKeyDown={(e) => {
                      if (e.key === 'Enter' || e.key === ' ') {
                        e.preventDefault();
                        setSelectedGroup(item.key);
                        setSearchQuery('');
                      }
                    }}
                  >
                    {item.isPlaylist && (
                      <button
                        type="button"
                        className="mp-card-delete-btn"
                        onClick={(e) => {
                          e.stopPropagation();
                          handleDeletePlaylist(item.key);
                        }}
                        title="Delete playlist"
                      >
                        <Trash2 size={12} />
                      </button>
                    )}
                    <div className={activeCategory === 'artist' ? 'mp-artist-avatar' : 'mp-dir-card-cover'}>
                      {item.coverTrackPath ? (
                        <img
                          src={`${apiBase}/cover?path=${encodeURIComponent(item.coverTrackPath)}`}
                          alt=""
                          loading="lazy"
                        />
                      ) : (
                        <ActiveCategoryIcon size={32} className="text-muted" />
                      )}
                    </div>
                    <div className="mp-artist-card-name" title={item.name}>
                      {item.name}
                    </div>
                    <div className="mp-artist-card-meta truncate" style={{ width: '100%' }} title={item.subtitle}>
                      {item.subtitle}
                    </div>
                  </div>
                ))
              )}
            </div>
          </>
        ) : (
          <>
            {/* Unified Detail Page Header for Artist / Album / Genre / Folder / Year / Playlist */}
            {GROUPED_CATEGORIES.includes(activeCategory) && selectedGroup && (
              <>
                <div className="mp-artist-page-header">
                  <button
                    type="button"
                    className="btn-xs"
                    onClick={() => {
                      if (activeCategory === 'album' && albumOriginArtist) {
                        setActiveCategory('artist');
                        setSelectedGroup(albumOriginArtist);
                        setAlbumOriginArtist('');
                        setSearchQuery('');
                      } else {
                        setSelectedGroup('');
                        setSearchQuery('');
                      }
                    }}
                    title={activeCategory === 'album' && albumOriginArtist ? `Back to ${albumOriginArtist}` : `Back to ${activeCategoryMeta.label}`}
                  >
                    <ArrowLeft size={13} />{' '}
                    {activeCategory === 'album' && albumOriginArtist ? albumOriginArtist : activeCategoryMeta.label}
                  </button>
                  <div className={activeCategory === 'artist' ? 'mp-artist-page-avatar' : 'mp-dir-page-cover'}>
                    {selectedGroupInfo?.coverTrackPath ? (
                      <img
                        src={`${apiBase}/cover?path=${encodeURIComponent(selectedGroupInfo.coverTrackPath)}`}
                        alt=""
                      />
                    ) : (
                      <ActiveCategoryIcon size={28} className="text-muted" />
                    )}
                  </div>
                  <div className="min-w-0 flex-1">
                    <div className="text-base font-bold text-primary truncate">
                      {selectedGroupInfo?.name || selectedGroup}
                    </div>
                    <div className="text-xs text-muted truncate">
                      {visibleTracks.length} song{visibleTracks.length === 1 ? '' : 's'}
                      {activeCategory === 'artist' && selectedArtistAlbums.length > 0
                        ? ` · ${selectedArtistAlbums.length} album${selectedArtistAlbums.length === 1 ? '' : 's'}`
                        : ''}
                      {selectedGroupInfo?.genres?.length > 0 && activeCategory === 'artist'
                        ? ` · ${selectedGroupInfo.genres.slice(0, 3).join(', ')}`
                        : ''}
                      {activeCategory !== 'artist' && selectedGroupInfo?.subtitle
                        ? ` · ${selectedGroupInfo.subtitle}`
                        : ''}
                    </div>
                  </div>
                  <div className="flex gap-2 flex-shrink-0 flex-wrap">
                    <button type="button" className="btn-primary text-xs" style={{ padding: '0.38rem 0.7rem' }} onClick={() => handlePlayAll(false)} disabled={visibleTracks.length === 0}>
                      <Play size={12} /> Play All
                    </button>
                    <button type="button" className="btn-secondary text-xs" style={{ padding: '0.38rem 0.65rem' }} onClick={() => handlePlayAll(true)} disabled={visibleTracks.length === 0}>
                      <Shuffle size={12} /> Shuffle
                    </button>
                    {activeCategory === 'playlist' && (
                      <>
                        <button
                          type="button"
                          className={showPlaylistFinder ? 'btn-primary text-xs' : 'btn-secondary text-xs'}
                          style={{ padding: '0.38rem 0.7rem' }}
                          onClick={() => setShowPlaylistFinder((prev) => !prev)}
                          title="Smart search your library by song name, artist, genre, or combinations to add songs to this playlist"
                        >
                          <Plus size={12} /> {showPlaylistFinder ? 'Hide Song Finder' : 'Find & Add Songs'}
                        </button>
                        <button
                          type="button"
                          className="btn-secondary text-xs"
                          style={{ padding: '0.38rem 0.65rem' }}
                          disabled={visibleTracks.length === 0}
                          onClick={() => handleExportPlaylist(selectedGroup, 'm3u8')}
                          title="Export this playlist as a UTF-8 .m3u8 file (best for Persian titles & mobile players)"
                        >
                          <Download size={12} /> .m3u8
                        </button>
                        <button
                          type="button"
                          className="btn-secondary text-xs"
                          style={{ padding: '0.38rem 0.65rem' }}
                          disabled={visibleTracks.length === 0}
                          onClick={() => handleExportPlaylist(selectedGroup, 'm3u')}
                          title="Export this playlist as a standard .m3u file"
                        >
                          <Download size={12} /> .m3u
                        </button>
                      </>
                    )}
                    {activeCategory === 'artist' && onSearchArtistOnline && selectedGroup !== 'Unknown Artist' && (
                      <button
                        type="button"
                        className="btn-secondary text-xs"
                        style={{ padding: '0.38rem 0.7rem' }}
                        onClick={() => onSearchArtistOnline(selectedGroup)}
                        title={`Search online for songs by ${selectedGroup} in Downloader`}
                      >
                        <Globe size={12} /> Search Online
                      </button>
                    )}
                  </div>
                </div>

                {activeCategory === 'playlist' && showPlaylistFinder && (
                  <div className="mp-playlist-finder">
                    <div className="flex items-center justify-between gap-2 flex-wrap mb-2">
                      <span className="text-xs font-semibold text-primary flex items-center gap-1.5">
                        <Sparkles size={13} /> Smart Playlist Song Finder
                      </span>
                      <span className="text-xxs text-muted">
                        Combine genres, artists, titles &amp; years — e.g. &quot;pop and rock by Sogand and Googoosh&quot;
                      </span>
                    </div>

                    <div className="flex items-center gap-2 mb-2.5">
                      <div className="mp-finder-search-box flex-1">
                        <Search size={14} className="mp-finder-search-icon" />
                        <input
                          type="text"
                          value={finderQuery}
                          onChange={(e) => setFinderQuery(e.target.value)}
                          placeholder='Search by song, genre, or artist — e.g. "pop and rock by Sogand and Googoosh"'
                        />
                        {finderQuery && (
                          <button type="button" className="mp-icon-btn" onClick={() => setFinderQuery('')} title="Clear search">
                            <X size={13} />
                          </button>
                        )}
                      </div>
                      {(finderQuery || finderArtists.length > 0 || finderGenres.length > 0 || finderYears.length > 0) && (
                        <button
                          type="button"
                          className="btn-xs"
                          onClick={() => {
                            setFinderQuery('');
                            setFinderArtists([]);
                            setFinderGenres([]);
                            setFinderYears([]);
                            setFinderSelected([]);
                            setOpenFinderDropdown('');
                          }}
                        >
                          Reset
                        </button>
                      )}
                    </div>

                    <div className="mp-finder-filters" ref={finderDropdownAreaRef}>
                      {[
                        {
                          id: 'artist',
                          label: 'Artists',
                          icon: User,
                          placeholder: 'Filter artists...',
                          selected: finderArtists,
                          setter: setFinderArtists,
                          options: finderDropdownOptions.artists,
                        },
                        {
                          id: 'genre',
                          label: 'Genres',
                          icon: Tag,
                          placeholder: 'Filter genres...',
                          selected: finderGenres,
                          setter: setFinderGenres,
                          options: finderDropdownOptions.genres,
                        },
                        {
                          id: 'year',
                          label: 'Years',
                          icon: Calendar,
                          placeholder: 'Filter years...',
                          selected: finderYears,
                          setter: setFinderYears,
                          options: finderDropdownOptions.years,
                        },
                      ].map((dd) => {
                        const isOpen = openFinderDropdown === dd.id;
                        const DdIcon = dd.icon;
                        const q = isOpen ? dropdownFilterText.trim().toLowerCase() : '';
                        const filteredOpts = q
                          ? dd.options.filter((o) => o.value.toLowerCase().includes(q))
                          : dd.options;
                        return (
                          <div key={dd.id} className="mp-finder-dropdown">
                            <button
                              type="button"
                              className={`mp-finder-dropdown-trigger ${isOpen ? 'open' : ''} ${dd.selected.length > 0 ? 'has-value' : ''}`}
                              onClick={() => {
                                setOpenFinderDropdown(isOpen ? '' : dd.id);
                                setDropdownFilterText('');
                              }}
                            >
                              <span className="flex items-center gap-1.5 min-w-0 truncate">
                                <DdIcon size={12} className="flex-shrink-0 opacity-75" />
                                <span className="truncate">
                                  {dd.selected.length === 0
                                    ? `${dd.label} (Any)`
                                    : dd.selected.length <= 2
                                    ? `${dd.label}: ${dd.selected.join(', ')}`
                                    : `${dd.label}: ${dd.selected.length} selected`}
                                </span>
                              </span>
                              <ChevronDown size={13} className={`flex-shrink-0 transition-transform ${isOpen ? 'rotate-180' : ''}`} />
                            </button>

                            {isOpen && (
                              <div className="mp-finder-dropdown-menu">
                                <div className="mp-finder-dropdown-search">
                                  <Search size={12} className="text-muted flex-shrink-0" />
                                  <input
                                    type="text"
                                    autoFocus
                                    value={dropdownFilterText}
                                    onChange={(e) => setDropdownFilterText(e.target.value)}
                                    placeholder={dd.placeholder}
                                  />
                                  {dd.selected.length > 0 && (
                                    <button
                                      type="button"
                                      className="btn-xs"
                                      style={{ padding: '0.1rem 0.35rem', fontSize: '0.68rem' }}
                                      onClick={() => dd.setter([])}
                                    >
                                      Clear
                                    </button>
                                  )}
                                </div>
                                <div className="mp-finder-dropdown-list">
                                  {filteredOpts.length === 0 ? (
                                    <div className="text-xxs text-muted p-2 text-center">No matches</div>
                                  ) : (
                                    filteredOpts.slice(0, 150).map((opt) => {
                                      const checked = dd.selected.includes(opt.value);
                                      return (
                                        <label key={opt.value} className="mp-finder-dropdown-item">
                                          <input
                                            type="checkbox"
                                            checked={checked}
                                            onChange={() => toggleFinderValue(dd.setter, opt.value)}
                                          />
                                          <span className="truncate flex-1">{opt.value}</span>
                                          <span className="text-xxs text-muted font-mono">{opt.count}</span>
                                        </label>
                                      );
                                    })
                                  )}
                                </div>
                              </div>
                            )}
                          </div>
                        );
                      })}
                    </div>

                    {(finderArtists.length > 0 || finderGenres.length > 0 || finderYears.length > 0) && (
                      <div className="flex items-center gap-1.5 flex-wrap mt-2">
                        {finderArtists.map((a) => (
                          <span key={`a-${a}`} className="mp-filter-chip">
                            Artist: {a}
                            <button type="button" onClick={() => toggleFinderValue(setFinderArtists, a)} aria-label={`Remove ${a}`}>
                              <X size={10} />
                            </button>
                          </span>
                        ))}
                        {finderGenres.map((g) => (
                          <span key={`g-${g}`} className="mp-filter-chip">
                            Genre: {g}
                            <button type="button" onClick={() => toggleFinderValue(setFinderGenres, g)} aria-label={`Remove ${g}`}>
                              <X size={10} />
                            </button>
                          </span>
                        ))}
                        {finderYears.map((y) => (
                          <span key={`y-${y}`} className="mp-filter-chip">
                            Year: {y}
                            <button type="button" onClick={() => toggleFinderValue(setFinderYears, y)} aria-label={`Remove ${y}`}>
                              <X size={10} />
                            </button>
                          </span>
                        ))}
                      </div>
                    )}

                    {(finderQuery || finderArtists.length > 0 || finderGenres.length > 0 || finderYears.length > 0) && (
                      <div className="mt-2.5">
                        <div className="flex items-center justify-between gap-2 flex-wrap mb-2">
                          <span className="text-xs text-secondary">
                            Found <strong className="text-primary">{playlistFinderMatches.length}</strong> matching song{playlistFinderMatches.length === 1 ? '' : 's'} not yet in this playlist
                          </span>
                          {playlistFinderMatches.length > 0 && (
                            <div className="flex items-center gap-2 flex-wrap">
                              {finderSelected.length > 0 && (
                                <button
                                  type="button"
                                  className="btn-primary text-xs"
                                  style={{ padding: '0.28rem 0.65rem' }}
                                  onClick={() => addTracksToPlaylist(selectedGroup, finderSelected)}
                                >
                                  <Plus size={12} /> Add Selected ({finderSelected.length})
                                </button>
                              )}
                              <button
                                type="button"
                                className="btn-secondary text-xs"
                                style={{ padding: '0.28rem 0.65rem' }}
                                onClick={() =>
                                  addTracksToPlaylist(
                                    selectedGroup,
                                    playlistFinderMatches.map((t) => t.file_path)
                                  )
                                }
                              >
                                <Plus size={12} /> Add All ({playlistFinderMatches.length})
                              </button>
                            </div>
                          )}
                        </div>

                        {playlistFinderMatches.length === 0 ? (
                          <div className="text-xs text-muted p-2 text-center">
                            No matching songs found in your scanned library.
                          </div>
                        ) : (
                          <div className="mp-finder-results">
                            {playlistFinderMatches.slice(0, 100).map((tr) => {
                              const checked = finderSelected.includes(tr.file_path);
                              return (
                                <div key={tr.file_path} className="mp-finder-row">
                                  <input
                                    type="checkbox"
                                    checked={checked}
                                    onChange={() =>
                                      setFinderSelected((prev) =>
                                        prev.includes(tr.file_path)
                                          ? prev.filter((p) => p !== tr.file_path)
                                          : [...prev, tr.file_path]
                                      )
                                    }
                                  />
                                  <div className="min-w-0 flex-1">
                                    <div className="text-xs font-semibold text-primary truncate">
                                      {tr.tags?.title || tr.file_name}
                                    </div>
                                    <div className="text-xxs text-muted truncate">
                                      {tr.tags?.artist || 'Unknown Artist'}
                                      {tr.tags?.genre ? ` · ${tr.tags.genre}` : ''}
                                      {tr.tags?.year ? ` · ${tr.tags.year}` : ''}
                                    </div>
                                  </div>
                                  <button
                                    type="button"
                                    className="btn-xs flex-shrink-0"
                                    onClick={() => addTracksToPlaylist(selectedGroup, [tr.file_path])}
                                  >
                                    <Plus size={11} /> Add
                                  </button>
                                </div>
                              );
                            })}
                            {playlistFinderMatches.length > 100 && (
                              <div className="text-xxs text-muted text-center p-1.5">
                                Showing first 100 of {playlistFinderMatches.length} matches — click &quot;Add All&quot; to add all {playlistFinderMatches.length}.
                              </div>
                            )}
                          </div>
                        )}
                      </div>
                    )}
                  </div>
                )}

                {activeCategory === 'artist' && selectedArtistAlbums.length > 0 && (
                  <div className="mp-artist-albums-shelf">
                    {selectedArtistAlbums.map((alb) => (
                      <button
                        key={alb.name}
                        type="button"
                        className="mp-album-chip-card"
                        onClick={() => jumpToAlbumFromArtist(alb.name, selectedGroup)}
                        title={`Open album "${alb.name}"`}
                      >
                        <div className="mp-album-chip-thumb">
                          {alb.coverTrackPath ? (
                            <img src={`${apiBase}/cover?path=${encodeURIComponent(alb.coverTrackPath)}`} alt="" loading="lazy" />
                          ) : (
                            <Disc size={16} className="text-muted" />
                          )}
                        </div>
                        <div className="min-w-0 flex-1">
                          <div className="text-xs font-semibold truncate">{alb.name}</div>
                          <div className="text-xxs text-muted">
                            {alb.year ? `${alb.year} · ` : ''}{alb.count} track{alb.count === 1 ? '' : 's'}
                          </div>
                        </div>
                      </button>
                    ))}
                  </div>
                )}
              </>
            )}

            <div className="mp-toolbar">
              <div className="mp-search-wrap">
                <Search size={14} className="text-muted" />
                <input
                  type="text"
                  className="mp-search-input"
                  placeholder={selectedGroup ? `Filter songs in ${selectedGroupInfo?.name || selectedGroup}...` : 'Filter songs, artists, albums, genres, folders...'}
                  value={searchQuery}
                  onChange={(e) => setSearchQuery(e.target.value)}
                />
                {searchQuery && (
                  <button type="button" className="mp-dir-remove" onClick={() => setSearchQuery('')}>
                    <X size={12} />
                  </button>
                )}
              </div>
              <select
                className="detail-input text-xs"
                style={{ width: 'auto', padding: '0.35rem 0.55rem' }}
                value={sortBy}
                onChange={(e) => {
                  const val = e.target.value;
                  setSortBy(val);
                  if (val === 'recent' || val === 'year' || val === 'duration') setTrackSortDir('desc');
                  else setTrackSortDir('asc');
                }}
              >
                <option value="title">Sort: Title / Name</option>
                <option value="artist">Sort: Artist</option>
                <option value="album">Sort: Album</option>
                <option value="genre">Sort: Genre</option>
                <option value="year">Sort: Year</option>
                <option value="duration">Sort: Duration</option>
                <option value="recent">Sort: Recently Added</option>
              </select>
              <button
                type="button"
                className="btn-xs font-mono"
                style={{ padding: '0.36rem 0.55rem' }}
                onClick={() => setTrackSortDir((d) => (d === 'asc' ? 'desc' : 'asc'))}
                title={trackSortDir === 'asc' ? 'Ascending (click for Z–A / Desc)' : 'Descending (click for A–Z / Asc)'}
              >
                {['year', 'duration', 'recent'].includes(sortBy)
                  ? (trackSortDir === 'asc' ? '↑ Old/Short' : '↓ New/Long')
                  : (trackSortDir === 'asc' ? 'A→Z' : 'Z→A')}
              </button>
              {visibleTracks.length > 0 && (
                <label className="text-xs flex items-center gap-1.5 cursor-pointer text-secondary" title="Select all visible songs">
                  <input
                    type="checkbox"
                    checked={visibleTracks.length > 0 && visibleTracks.every((t) => selectedPaths.includes(t.file_path))}
                    onChange={toggleSelectAllVisible}
                  />
                  <span>Select All</span>
                </label>
              )}
              {playingFile && !playingFile.is_remote_stream && (
                <button
                  type="button"
                  className="btn-secondary text-xs"
                  style={{ padding: '0.38rem 0.65rem' }}
                  onClick={triggerJumpToPlaying}
                  title="Scroll to the currently playing song"
                >
                  <LocateFixed size={12} /> Playing
                </button>
              )}
              {!(GROUPED_CATEGORIES.includes(activeCategory) && selectedGroup) && (
                <>
                  <button type="button" className="btn-primary text-xs" style={{ padding: '0.38rem 0.7rem' }} onClick={() => handlePlayAll(false)} disabled={visibleTracks.length === 0}>
                    <Play size={12} /> Play All
                  </button>
                  <button type="button" className="btn-secondary text-xs" style={{ padding: '0.38rem 0.65rem' }} onClick={() => handlePlayAll(true)} disabled={visibleTracks.length === 0}>
                    <Shuffle size={12} /> Shuffle
                  </button>
                </>
              )}
            </div>

        {/* Multi-Select Batch Action Bar */}
        {selectedPaths.length > 0 && (
          <div className="mp-batch-bar">
            <span className="text-xs font-semibold text-primary">
              {selectedPaths.length} song(s) selected
            </span>
            <div className="flex items-center gap-2 flex-wrap">
              <button
                type="button"
                className="btn-primary text-xs"
                style={{ padding: '0.32rem 0.7rem' }}
                disabled={isBatchPlayerBusy}
                onClick={handleBatchFixMetadataSelected}
              >
                {isBatchPlayerBusy ? <RefreshCw size={12} className="animate-spin" /> : <Sparkles size={12} />}
                Fix Metadata Selected
              </button>
              <button
                type="button"
                className="btn-secondary text-xs"
                style={{ padding: '0.32rem 0.7rem' }}
                disabled={isBatchPlayerBusy}
                onClick={openBatchTagEditor}
                title="Edit Artist, Album, Genre, Year, etc. across all selected songs at once"
              >
                <Edit3 size={12} /> Edit Tags Selected
              </button>
              <button
                type="button"
                className="btn-secondary text-xs"
                style={{ padding: '0.32rem 0.7rem' }}
                disabled={isBatchPlayerBusy}
                onClick={() => handleMoveTracks(selectedPaths)}
              >
                <FolderInput size={12} /> Move Selected
              </button>
              <button
                type="button"
                className="btn-danger text-xs"
                style={{ padding: '0.32rem 0.7rem' }}
                disabled={isBatchPlayerBusy}
                onClick={handleBatchDeleteSelected}
              >
                <Trash2 size={12} /> Delete Selected
              </button>
              <button
                type="button"
                className="btn-xs"
                disabled={isBatchPlayerBusy}
                onClick={() => setSelectedPaths([])}
              >
                Clear
              </button>
            </div>
          </div>
        )}

        {/* Track List */}
        <div className="mp-track-list">
          {isScanning ? (
            <div className="text-center p-4 text-muted">
              <RefreshCw size={26} className="animate-spin mx-auto mb-2" />
              <p className="text-xs">Scanning your music folders...</p>
            </div>
          ) : visibleTracks.length === 0 ? (
            <div className="text-center p-4 text-muted">
              <Music size={34} className="mx-auto mb-2 opacity-60" />
              <p className="text-xs">
                {activeCategory === 'playlist' && playlists.length === 0
                  ? 'Create a playlist on the left, then click + on any song to add it.'
                  : 'No matching tracks in this view.'}
              </p>
            </div>
          ) : (
            visibleTracks.map((track) => {
              const isCurrent = playingFile?.file_path === track.file_path;
              const isSelected = selectedPaths.includes(track.file_path);
              const isFav = favorites.includes(track.file_path);
              const thumb = coverUrlFor(track);
              const hasSynced = Boolean(track.tags?.synced_lyrics || fetchedLyricsMap[track.file_path]?.synced_lyrics);
              return (
                <div
                  key={track.file_path}
                  ref={isCurrent ? playingRowRef : null}
                  className={`mp-track-row ${isCurrent ? 'active' : ''} ${isSelected ? 'selected' : ''} ${jumpFlashPath === track.file_path ? 'jump-flash' : ''}`}
                  onClick={() => {
                    if (isCurrent) onTogglePlayPause();
                    else onPlayTrack(track, visibleTracks);
                  }}
                >
                  <div
                    className="flex items-center flex-shrink-0"
                    onClick={(e) => e.stopPropagation()}
                  >
                    <input
                      type="checkbox"
                      checked={isSelected}
                      onChange={() => toggleSelectTrack(track.file_path)}
                      aria-label={`Select ${track.tags?.title || track.file_name}`}
                    />
                  </div>
                  <div className="mp-track-thumb">
                    {thumb ? (
                      <img src={thumb} alt="" loading="lazy" />
                    ) : (
                      <Music size={15} className="text-muted" />
                    )}
                    <div className="mp-track-play-overlay">
                      {isCurrent && isPlaying ? <Pause size={13} /> : <Play size={13} />}
                    </div>
                  </div>
                  <div className="min-w-0 flex-1">
                    <div className="mp-track-title truncate">{track.tags?.title || track.file_name}</div>
                    <div className="mp-track-sub truncate">
                      <span>{track.tags?.artist || 'Unknown Artist'}</span>
                      {track.tags?.album && track.tags.album !== 'Unknown Album' && (
                        <>
                          <span> · </span>
                          <button
                            type="button"
                            className="mp-album-inline-link"
                            onClick={(e) => {
                              e.stopPropagation();
                              jumpToAlbumFromArtist(track.tags.album, track.tags?.artist || '');
                            }}
                            title={`Go to album "${track.tags.album}"`}
                          >
                            {track.tags.album}
                          </button>
                        </>
                      )}
                      {activeCategory === 'folder' && track.folder_label && (
                        <span> · {track.folder_label}</span>
                      )}
                    </div>
                  </div>
                  <div className="mp-track-meta">
                    {track.tags?.genre && track.tags.genre !== 'Unknown Genre' && (
                      <span className="mp-meta-tag">{track.tags.genre}</span>
                    )}
                    {hasSynced && <span className="badge badge-lyrics" style={{ fontSize: '0.6rem', padding: '0.1rem 0.35rem' }}>LRC</span>}
                    <span className="font-mono text-xxs text-muted">{formatTime(track.duration)}</span>
                  </div>
                  <div className="mp-track-actions" onClick={(e) => e.stopPropagation()}>
                    <button
                      type="button"
                      className={`mp-icon-btn ${isFav ? 'fav-active' : ''}`}
                      onClick={() => toggleFavorite(track.file_path)}
                      title={isFav ? 'Remove from Favorites' : 'Add to Favorites'}
                    >
                      <Heart size={13} fill={isFav ? 'currentColor' : 'none'} />
                    </button>
                    <div style={{ position: 'relative' }}>
                      <button
                        type="button"
                        className="mp-icon-btn"
                        onClick={() =>
                          setPlaylistMenuTrack(playlistMenuTrack === track.file_path ? null : track.file_path)
                        }
                        title="Add / remove from playlist"
                      >
                        <ListMusic size={13} />
                      </button>
                      {playlistMenuTrack === track.file_path && (
                        <div className="mp-playlist-popover">
                          <div className="text-xxs font-semibold text-muted mb-1">Add to Playlist</div>
                          {playlists.length === 0 ? (
                            <div className="text-xxs text-muted">No playlists yet.</div>
                          ) : (
                            playlists.map((pl) => {
                              const inPl = pl.tracks.includes(track.file_path);
                              return (
                                <label key={pl.id} className="mp-popover-item">
                                  <input
                                    type="checkbox"
                                    checked={inPl}
                                    onChange={() => toggleTrackInPlaylist(pl.id, track.file_path)}
                                  />
                                  <span className="truncate">{pl.name}</span>
                                </label>
                              );
                            })
                          )}
                        </div>
                      )}
                    </div>
                    <button
                      type="button"
                      className="mp-icon-btn"
                      onClick={() => openQuickTagEditor(track)}
                      title={`Edit tags & lyrics for "${track.tags?.title || track.file_name}"`}
                    >
                      <Edit3 size={13} />
                    </button>
                    <button
                      type="button"
                      className="mp-icon-btn"
                      disabled={Boolean(fixingTrackPath)}
                      onClick={() => handleFixTrackMetadata(track)}
                      title={`Fix metadata, cover art & lyrics for "${track.tags?.title || track.file_name}"`}
                    >
                      {fixingTrackPath === track.file_path ? (
                        <RefreshCw size={13} className="animate-spin" />
                      ) : (
                        <Sparkles size={13} />
                      )}
                    </button>
                    <button
                      type="button"
                      className="mp-icon-btn"
                      disabled={isBatchPlayerBusy}
                      onClick={() => handleMoveTracks([track.file_path])}
                      title={`Move "${track.file_name}" to another folder`}
                    >
                      <FolderInput size={13} />
                    </button>
                    <button
                      type="button"
                      className="mp-icon-btn mp-delete-btn"
                      onClick={() => handleDeleteTrackFromDisk(track)}
                      title={`Permanently delete "${track.file_name}" from disk`}
                    >
                      <Trash2 size={13} />
                    </button>
                  </div>
                </div>
              );
            })
          )}
        </div>
          </>
        )}
      </div>

      {/* RIGHT PANE: Now Playing + Live Synced Lyrics (hidden on full-screen directory grid) */}
      {!isDirectoryFullScreen && (
      <aside className="mp-now-playing">
        {!nowPlayingTrack ? (
          <div className="mp-empty-now">
            <Music size={42} className="opacity-50 mb-2" />
            <p className="text-sm font-semibold">Nothing Playing</p>
            <p className="text-xs text-muted">Select any song to play and view live synced lyrics.</p>
          </div>
        ) : (
          <>
            <div className="mp-np-header">
              <div className="mp-np-cover">
                {coverUrlFor(nowPlayingTrack) ? (
                  <img src={coverUrlFor(nowPlayingTrack)} alt="Album Art" />
                ) : (
                  <Music size={34} className="text-muted" />
                )}
              </div>
              <div className="min-w-0 flex-1">
                <div className="mp-np-title truncate">{nowPlayingTrack.tags?.title || nowPlayingTrack.file_name}</div>
                <div className="mp-np-artist truncate">{nowPlayingTrack.tags?.artist || 'Unknown Artist'}</div>
                <div className="text-xxs text-muted truncate">
                  {[nowPlayingTrack.tags?.album, nowPlayingTrack.tags?.year, nowPlayingTrack.tags?.genre]
                    .filter((x) => x && x !== 'Unknown Album' && x !== 'Unknown Genre')
                    .join(' · ')}
                </div>
                <div className="flex items-center gap-1.5 mt-2">
                  <button
                    type="button"
                    className={`btn-xs ${playerShuffle ? 'active-mode' : ''}`}
                    style={{ padding: '0.32rem 0.45rem' }}
                    onClick={onToggleShuffle}
                    title={playerShuffle ? 'Shuffle: On' : 'Shuffle: Off'}
                    aria-label={playerShuffle ? 'Shuffle: On' : 'Shuffle: Off'}
                  >
                    <Shuffle size={13} />
                  </button>
                  <button
                    type="button"
                    className={`btn-xs ${playerRepeat !== 'off' ? 'active-mode' : ''}`}
                    style={{ padding: '0.32rem 0.45rem', position: 'relative' }}
                    onClick={onCycleRepeat}
                    title={playerRepeat === 'off' ? 'Repeat: Off' : playerRepeat === 'all' ? 'Repeat: All' : 'Repeat: One'}
                    aria-label={playerRepeat === 'off' ? 'Repeat: Off' : playerRepeat === 'all' ? 'Repeat: All' : 'Repeat: One'}
                  >
                    <Repeat size={13} />
                    {playerRepeat === 'one' && (
                      <span style={{ fontSize: '0.58rem', fontWeight: 700, marginLeft: '2px' }}>1</span>
                    )}
                  </button>
                  <button
                    type="button"
                    className="btn-xs"
                    style={{ padding: '0.32rem 0.45rem' }}
                    onClick={() => openQuickTagEditor(nowPlayingTrack)}
                    title="Edit tags & lyrics directly"
                    aria-label="Edit tags"
                  >
                    <Edit3 size={13} />
                  </button>
                  <button
                    type="button"
                    className="btn-xs"
                    style={{ padding: '0.32rem 0.45rem' }}
                    disabled={Boolean(fixingTrackPath)}
                    onClick={() => handleFixTrackMetadata(nowPlayingTrack)}
                    title={fixingTrackPath === nowPlayingTrack.file_path ? 'Fixing metadata...' : 'Fix metadata, cover art & synced lyrics'}
                    aria-label="Fix metadata"
                  >
                    {fixingTrackPath === nowPlayingTrack.file_path ? (
                      <RefreshCw size={13} className="animate-spin" />
                    ) : (
                      <Sparkles size={13} />
                    )}
                  </button>
                  <button
                    type="button"
                    className="btn-xs mp-delete-btn"
                    style={{ padding: '0.32rem 0.45rem' }}
                    onClick={() => handleDeleteTrackFromDisk(nowPlayingTrack)}
                    title={`Permanently delete "${nowPlayingTrack.file_name}" from disk`}
                    aria-label="Delete track"
                  >
                    <Trash2 size={13} />
                  </button>
                </div>
              </div>
            </div>

            <div className="mp-lyrics-card">
              <div className="mp-section-header" style={{ marginBottom: '0.45rem' }}>
                <span>{parsedNowLyrics.length > 0 ? 'Synced Lyrics' : 'Lyrics'}</span>
                <div className="flex items-center gap-1">
                  {fetchedLyricsMap[nowPlayingTrack.file_path] && !fetchedLyricsMap[nowPlayingTrack.file_path].saved && (
                    <button
                      type="button"
                      className="btn-xs"
                      disabled={isSavingNowLyrics}
                      onClick={handleSaveFetchedLyricsToFile}
                      title="Retry embedding these lyrics into the audio file"
                    >
                      <Save size={11} /> {isSavingNowLyrics ? 'Saving...' : 'Retry Save'}
                    </button>
                  )}
                  <button
                    type="button"
                    className="btn-xs"
                    disabled={isFindingNowLyrics}
                    onClick={handleFindNowPlayingLyrics}
                    title="Search synced lyrics online for this track"
                  >
                    {isFindingNowLyrics ? <RefreshCw size={11} className="animate-spin" /> : <Sparkles size={11} />}
                    {isFindingNowLyrics ? 'Finding...' : 'Find Lyrics'}
                  </button>
                </div>
              </div>

              {parsedNowLyrics.length > 0 ? (
                <div className="mp-synced-lyrics-scroll">
                  {parsedNowLyrics.map((line, idx) => {
                    const isActive = idx === activeLyricIndex;
                    const isPast = activeLyricIndex >= 0 && idx < activeLyricIndex;
                    return (
                      <button
                        key={idx}
                        ref={isActive ? activeLyricRef : null}
                        type="button"
                        className={`mp-lyric-line ${isActive ? 'active' : ''} ${isPast ? 'past' : ''}`}
                        onClick={() => onSeek(line.seconds)}
                        title={`Jump to ${line.time}`}
                      >
                        {line.text || '♪'}
                      </button>
                    );
                  })}
                </div>
              ) : nowPlainLyrics ? (
                <div className="mp-plain-lyrics-scroll">{nowPlainLyrics}</div>
              ) : (
                <div className="mp-empty-lyrics">
                  <p className="text-xs text-muted">No embedded lyrics for this song yet.</p>
                  <button
                    type="button"
                    className="btn-secondary text-xs mt-2"
                    disabled={isFindingNowLyrics}
                    onClick={handleFindNowPlayingLyrics}
                  >
                    <Sparkles size={12} /> Find Synced Lyrics
                  </button>
                </div>
              )}
            </div>
          </>
        )}
      </aside>
      )}
      {/* Batch Tag Editor Modal inside Music Player */}
      {showBatchTagModal && (
        <div
          className="overlay"
          style={{ zIndex: 120 }}
          onClick={() => {
            if (!isSavingBatchTags) setShowBatchTagModal(false);
          }}
        >
          <div
            className="glass-panel"
            style={{ width: 'min(580px, 92vw)', padding: '1.25rem' }}
            onClick={(e) => e.stopPropagation()}
          >
            <div className="flex items-center justify-between gap-2 mb-2">
              <div className="text-sm font-bold text-primary flex items-center gap-2">
                <Edit3 size={15} /> Batch Edit Metadata ({selectedPaths.length} songs)
              </div>
              <button
                type="button"
                className="btn-xs"
                disabled={isSavingBatchTags}
                onClick={() => setShowBatchTagModal(false)}
              >
                <X size={13} />
              </button>
            </div>
            <p className="text-xs text-secondary mb-3">
              Only fields you type into will be updated across the selected songs. Blank fields keep each song&apos;s existing value (Title, Cover Art &amp; Lyrics are always preserved).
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
                    placeholder={batchTagPlaceholders[field] || 'Leave empty to keep'}
                    value={batchTagDraft[field] || ''}
                    onChange={(e) =>
                      setBatchTagDraft((prev) => ({ ...prev, [field]: e.target.value }))
                    }
                  />
                </div>
              ))}
            </div>

            <div className="flex items-center justify-end gap-2">
              <button
                type="button"
                className="btn-secondary text-xs"
                disabled={isSavingBatchTags}
                onClick={() => setShowBatchTagModal(false)}
              >
                Cancel
              </button>
              <button
                type="button"
                className="btn-primary text-xs"
                disabled={isSavingBatchTags}
                onClick={handleSaveBatchTagPatch}
              >
                <Save size={13} /> {isSavingBatchTags ? 'Applying...' : `Apply to ${selectedPaths.length} Songs`}
              </button>
            </div>
          </div>
        </div>
      )}

      {/* Quick Inline Tag Editor Modal inside Music Player */}
      {editingTrack && editDraft && (
        <div
          className="overlay"
          style={{ zIndex: 120 }}
          onClick={() => {
            if (!isSavingTrackEdit) {
              setEditingTrack(null);
              setEditDraft(null);
            }
          }}
        >
          <div
            className="glass-panel"
            style={{ width: 'min(680px, 92vw)', maxHeight: '86vh', overflowY: 'auto', padding: '1.25rem' }}
            onClick={(e) => e.stopPropagation()}
          >
            <div className="flex items-center justify-between gap-2 mb-3">
              <div className="min-w-0">
                <div className="text-sm font-bold text-primary flex items-center gap-2">
                  <Edit3 size={15} /> Edit Song Tags
                </div>
                <div className="text-xxs text-muted truncate">{editingTrack.file_name}</div>
              </div>
              <button
                type="button"
                className="btn-xs"
                disabled={isSavingTrackEdit}
                onClick={() => {
                  setEditingTrack(null);
                  setEditDraft(null);
                }}
              >
                <X size={13} />
              </button>
            </div>

            <div className="np-details-grid mb-3">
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
                    value={editDraft[field] || ''}
                    onChange={(e) => setEditDraft((prev) => ({ ...prev, [field]: e.target.value }))}
                  />
                </div>
              ))}
            </div>

            <div className="meta-field mb-3">
              <label>Synced Lyrics (LRC)</label>
              <textarea
                className="textarea-lyrics font-mono"
                style={{ minHeight: '90px' }}
                placeholder="[00:12.34]Synced lyric line..."
                value={editDraft.synced_lyrics || ''}
                onChange={(e) => setEditDraft((prev) => ({ ...prev, synced_lyrics: e.target.value }))}
              />
            </div>

            <div className="meta-field mb-3">
              <label>Plain Lyrics</label>
              <textarea
                className="textarea-lyrics"
                style={{ minHeight: '90px' }}
                placeholder="Plain lyrics..."
                value={editDraft.lyrics || ''}
                onChange={(e) => setEditDraft((prev) => ({ ...prev, lyrics: e.target.value }))}
              />
            </div>

            <div className="flex items-center justify-end gap-2">
              <button
                type="button"
                className="btn-secondary text-xs"
                disabled={isSavingTrackEdit}
                onClick={() => {
                  setEditingTrack(null);
                  setEditDraft(null);
                }}
              >
                Cancel
              </button>
              <button
                type="button"
                className="btn-primary text-xs"
                disabled={isSavingTrackEdit}
                onClick={handleSaveQuickTrackEdit}
              >
                <Save size={13} /> {isSavingTrackEdit ? 'Saving...' : 'Save Changes'}
              </button>
            </div>
          </div>
        </div>
      )}
    </div>
  );
}
