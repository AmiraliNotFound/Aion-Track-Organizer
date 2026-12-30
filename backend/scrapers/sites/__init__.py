"""Central registry of all per-website scrapers."""

from typing import Dict

from backend.scrapers.base import BaseMusicScraper
from backend.scrapers.sites.aftabmusic import AftabMusicScraper
from backend.scrapers.sites.archive_org import InternetArchiveScraper
from backend.scrapers.sites.beatmastering import BeatMasteringScraper
from backend.scrapers.sites.bir_music import BirMusicScraper
from backend.scrapers.sites.freemusicarchive import FreeMusicArchiveScraper
from backend.scrapers.sites.gisomusic import GisoMusicScraper
from backend.scrapers.sites.goodmusics import GoodMusicsScraper
from backend.scrapers.sites.melonmusic import MelonMusicScraper
from backend.scrapers.sites.melovaz import MelovazScraper
from backend.scrapers.sites.musicdagh import MusicDaghScraper
from backend.scrapers.sites.musicdel import MusicDelScraper
from backend.scrapers.sites.musics_fa import MusicsFaScraper
from backend.scrapers.sites.musics_mehr import MusicsMehrScraper
from backend.scrapers.sites.nex1 import Nex1Scraper
from backend.scrapers.sites.nicmusic import NicMusicScraper
from backend.scrapers.sites.pardismusic import PardisMusicScraper
from backend.scrapers.sites.planned import (
    BandcampScraper,
    JamendoScraper,
    MusopenScraper,
)
from backend.scrapers.sites.pop_music import PopMusicScraper
from backend.scrapers.sites.rozmusic import RozMusicScraper
from backend.scrapers.sites.rubik_music import RubikMusicScraper
from backend.scrapers.sites.sevilmusics import SevilMusicsScraper
from backend.scrapers.sites.songsara import SongsaraScraper
from backend.scrapers.sites.soundtracks import SoundtracksScraper
from backend.scrapers.sites.systemmusic import SystemMusicScraper
from backend.scrapers.sites.tajmusics import TajMusicsScraper
from backend.scrapers.sites.teh_dl import TehDlScraper
from backend.scrapers.sites.ultramusic import UltraMusicScraper
from backend.scrapers.sites.upmusics import UpMusicsScraper
from backend.scrapers.sites.vmusic import VMusicScraper
from backend.scrapers.sites.worldofmusic import WorldOfMusicScraper

PROVIDERS: Dict[str, BaseMusicScraper] = {
    # Active Persian scrapers (16)
    "melonmusic": MelonMusicScraper(),
    "aftabmusic": AftabMusicScraper(),
    "gisomusic": GisoMusicScraper(),
    "tajmusics": TajMusicsScraper(),
    "musics_mehr": MusicsMehrScraper(),
    "rubik_music": RubikMusicScraper(),
    "nex1": Nex1Scraper(),
    "beatmastering": BeatMasteringScraper(),
    "systemmusic": SystemMusicScraper(),
    "upmusics": UpMusicsScraper(),
    "musics_fa": MusicsFaScraper(),
    "sevilmusics": SevilMusicsScraper(),
    "rozmusic": RozMusicScraper(),
    "musicdel": MusicDelScraper(),
    "bir_music": BirMusicScraper(),
    "pop_music": PopMusicScraper(),
    "pardismusic": PardisMusicScraper(),
    "goodmusics": GoodMusicsScraper(),
    # Active Foreign / Rock / Instrumental / Soundtrack scrapers (11)
    "worldofmusic": WorldOfMusicScraper(),
    "vmusic": VMusicScraper(),
    "songsara": SongsaraScraper(),
    "melovaz": MelovazScraper(),
    "musicdagh": MusicDaghScraper(),
    "soundtracks": SoundtracksScraper(),
    "nicmusic": NicMusicScraper(),
    "ultramusic": UltraMusicScraper(),
    "teh_dl": TehDlScraper(),
    "archive_org": InternetArchiveScraper(),
    "freemusicarchive": FreeMusicArchiveScraper(),
    # Restricted / API-key-required sites listed for reference (3)
    "jamendo": JamendoScraper(),
    "bandcamp": BandcampScraper(),
    "musopen": MusopenScraper(),
}
