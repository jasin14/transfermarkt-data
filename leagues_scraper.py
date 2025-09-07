#!/usr/bin/env python3

import asyncio
import random
import requests
import json
import time
import re
import csv
from datetime import datetime, timedelta
from pathlib import Path
from typing import List, Dict, Optional, Tuple
from datetime import datetime
import os

class LeaguesScraper:
    """Scraper dla wszystkich lig z leagues.csv używający endpoint /competitions/clubs"""
    
    def __init__(self, base_url="http://localhost:8000"):
        self.base_url = base_url.rstrip('/')
        
        # CLEAN ORGANIZATION - Only 2 main folders (zachowujemy tę samą strukturę)
        self.cache_dir = Path("cache")
        self.data_dir = Path("scraped_data") 
        
        # Clean subfolders
        self.competitions_cache = self.cache_dir / "competitions"
        self.clubs_cache = self.cache_dir / "clubs"
        self.players_cache = self.cache_dir / "players"
        
        self.competitions_data = self.data_dir / "competitions_clubs"
        self.players_data = self.data_dir / "clubs_players"
        
        # Create all directories
        for dir_path in [self.cache_dir, self.data_dir, 
                        self.competitions_cache, self.clubs_cache, self.players_cache,
                        self.competitions_data, self.players_data]:
            dir_path.mkdir(exist_ok=True)
        
        # Load league codes from CSV
        self.league_codes = self.load_league_codes()
        
        # Configuration (zachowujemy te same ustawienia)
        self.min_delay = 25
        self.max_delay = 40
        self.max_retries = 3
        self.retry_delay = 15
        self.cache_expiry_hours = 24
        
        # Statistics
        self.stats = {
            "cache_hits": 0,
            "cache_misses": 0,
            "leagues_processed": 0,
            "total_clubs": 0,
            "total_players": 0,
            "successful_requests": 0,
            "failed_requests": 0,
            "start_time": None,
            "end_time": None,
            "skipped_existing_data": 0  # Nowa statystyka
        }
    
    def load_league_codes(self) -> List[str]:
        """Ładuje kody lig z pliku leagues.csv"""
        leagues_file = Path("leagues.csv")
        if not leagues_file.exists():
            self.log("❌ Plik leagues.csv nie został znaleziony!", "ERROR")
            return []
        
        codes = []
        try:
            with open(leagues_file, 'r', encoding='utf-8') as f:
                reader = csv.reader(f)
                for row in reader:
                    if row and row[0].strip():  # Pomijamy puste linie
                        codes.append(row[0].strip())
            
            self.log(f"✅ Załadowano {len(codes)} kodów lig z leagues.csv", "SUCCESS")
            return codes
        except Exception as e:
            self.log(f"❌ Błąd podczas ładowania leagues.csv: {e}", "ERROR")
            return []
    
    def log(self, message: str, level="INFO"):
        timestamp = datetime.now().strftime("%H:%M:%S")
        icons = {
            "SUCCESS": "✅",
            "WARNING": "⚠️", 
            "ERROR": "❌",
            "CACHE": "💾",
            "REQUEST": "🌐",
            "INFO": "ℹ️",
            "SKIP": "⏭️"
        }
        icon = icons.get(level, "ℹ️")
        print(f"[{timestamp}] {icon} {message}")
    
    def get_cache_path(self, cache_type: str, identifier: str) -> Path:
        """Get cache file path for identifier"""
        safe_id = re.sub(r'[^\w\-_]', '_', identifier)
        
        if cache_type == "competitions_clubs":
            return self.competitions_cache / f"clubs_{safe_id}.json"
        elif cache_type == "clubs_players":
            return self.clubs_cache / f"players_{safe_id}.json"
        else:
            return self.cache_dir / f"{cache_type}_{safe_id}.json"
    
    def get_data_path(self, data_type: str, identifier: str, name: str = "") -> Path:
        """Get data file path for saving scraped data"""
        safe_id = re.sub(r'[^\w\-_]', '_', identifier)
        safe_name = re.sub(r'[^\w\-_\s]', '_', name)[:50]  # Limit name length
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        
        if data_type == "competitions_clubs":
            filename = f"{safe_id}_{safe_name}_{timestamp}.json"
            return self.competitions_data / filename
        elif data_type == "clubs_players":
            filename = f"{safe_id}_{safe_name}_{timestamp}.json"
            return self.players_data / filename
        else:
            return self.data_dir / f"{data_type}_{safe_id}_{timestamp}.json"
    
    def check_existing_data(self, data_type: str, identifier: str) -> bool:
        """Sprawdza czy dane już istnieją w scraped_data"""
        safe_id = re.sub(r'[^\w\-_]', '_', identifier)
        
        if data_type == "competitions_clubs":
            folder = self.competitions_data
            pattern = f"{safe_id}_*"
        elif data_type == "clubs_players":
            folder = self.players_data  
            pattern = f"{safe_id}_*"
        else:
            return False
        
        # Sprawdź czy istnieją pliki pasujące do wzorca
        existing_files = list(folder.glob(pattern))
        return len(existing_files) > 0
    
    def is_cache_valid(self, file_path: Path) -> bool:
        """Check if cache is still valid"""
        if not file_path.exists():
            return False
        
        file_age = datetime.now() - datetime.fromtimestamp(file_path.stat().st_mtime)
        return file_age < timedelta(hours=self.cache_expiry_hours)
    
    def load_cache(self, cache_path: Path) -> Optional[dict]:
        """Load data from cache"""
        if not self.is_cache_valid(cache_path):
            return None
        
        try:
            with open(cache_path, 'r', encoding='utf-8') as f:
                data = json.load(f)
            self.stats["cache_hits"] += 1
            self.log(f"💾 Cache hit: {cache_path.name}", "CACHE")
            return data
        except Exception as e:
            self.log(f"❌ Cache read error: {e}", "ERROR")
            return None
    
    def save_cache(self, cache_path: Path, data: dict):
        """Save data to cache"""
        try:
            with open(cache_path, 'w', encoding='utf-8') as f:
                json.dump(data, f, indent=2, ensure_ascii=False)
            self.log(f"💾 Cached: {cache_path.name}", "CACHE")
        except Exception as e:
            self.log(f"❌ Cache save error: {e}", "ERROR")
    
    def save_data(self, data_path: Path, data: dict):
        """Save scraped data"""
        try:
            with open(data_path, 'w', encoding='utf-8') as f:
                json.dump(data, f, indent=2, ensure_ascii=False)
            self.log(f"✅ Saved: {data_path.name}", "SUCCESS")
        except Exception as e:
            self.log(f"❌ Data save error: {e}", "ERROR")
    
    async def delay_if_needed(self, used_cache: bool = False):
        """Opóźnienie TYLKO gdy nie użyliśmy cache (rzeczywisty request do Transfermarkt)"""
        if not used_cache:
            delay_time = random.uniform(self.min_delay, self.max_delay)
            self.log(f"⏱️ Waiting {delay_time:.1f}s (real request)...")
            await asyncio.sleep(delay_time)
        else:
            self.log(f"🚀 No delay needed (cache hit)", "CACHE")
    
    async def request_with_cache(self, endpoint: str, cache_type: str, identifier: str) -> Tuple[Optional[dict], bool]:
        """Make request with caching - returns (data, used_cache)"""
        
        # Check cache first
        cache_path = self.get_cache_path(cache_type, identifier)
        cached_data = self.load_cache(cache_path)
        if cached_data:
            return cached_data, True  # używa cache
        
        # Cache miss - make request
        self.stats["cache_misses"] += 1
        url = f"{self.base_url}/{endpoint.lstrip('/')}"
        
        for attempt in range(1, self.max_retries + 1):
            try:
                self.log(f"🌐 [{attempt}/{self.max_retries}] {url}", "REQUEST")
                response = requests.get(url, timeout=60)
                
                if response.status_code == 200:
                    data = response.json()
                    
                    # Save to cache
                    self.save_cache(cache_path, data)
                    
                    self.stats["successful_requests"] += 1
                    return data, False  # nie używa cache
                    
                elif response.status_code == 503:
                    self.log(f"⚠️ Server busy (503), attempt {attempt}/{self.max_retries}", "WARNING")
                    if attempt < self.max_retries:
                        await asyncio.sleep(self.retry_delay)
                        continue
                else:
                    self.log(f"❌ HTTP {response.status_code}", "ERROR")
                    
            except requests.exceptions.Timeout:
                self.log(f"⚠️ Timeout on attempt {attempt}/{self.max_retries}", "WARNING")
                if attempt < self.max_retries:
                    await asyncio.sleep(self.retry_delay)
                    continue
            except Exception as e:
                self.log(f"❌ Error: {e}", "ERROR")
        
        self.stats["failed_requests"] += 1
        return None, False
    
    async def get_clubs_for_league(self, league_code: str):
        """Pobiera kluby dla danej ligi używając endpoint /competitions/{league_code}/clubs"""
        self.log(f"🏛️ Getting clubs for league: {league_code}")
        
        # Sprawdź czy dane już istnieją w scraped_data
        if self.check_existing_data("competitions_clubs", league_code):
            self.log(f"⏭️ Data already exists for league {league_code}, skipping save to scraped_data", "SKIP")
            self.stats["skipped_existing_data"] += 1
            
            # Ale nadal pobierz z cache dla dalszego przetwarzania
            data, used_cache = await self.request_with_cache(
                f"competitions/{league_code}/clubs",
                "competitions_clubs", 
                league_code
            )
            
            if not data:
                self.log(f"❌ Failed to get clubs for league {league_code}", "ERROR")
                return [], "", used_cache
            
            clubs = data.get('clubs', [])
            competition_name = data.get('competition', {}).get('name', f'League {league_code}')
            
            self.log(f"✅ Found {len(clubs)} clubs in {competition_name} (existing data)", "SUCCESS")
            self.stats["total_clubs"] += len(clubs)
            
            return clubs, competition_name, used_cache
        
        # Pobierz dane z API/cache
        data, used_cache = await self.request_with_cache(
            f"competitions/{league_code}/clubs",
            "competitions_clubs",
            league_code
        )
        
        if not data:
            self.log(f"❌ Failed to get clubs for league {league_code}", "ERROR")
            return [], "", used_cache
        
        clubs = data.get('clubs', [])
        competition_name = data.get('competition', {}).get('name', f'League {league_code}')
        
        # Zapisz nowe dane do scraped_data
        if clubs:
            data_path = self.get_data_path("competitions_clubs", league_code, competition_name)
            self.save_data(data_path, {
                "league_code": league_code,
                "competition_name": competition_name,
                "clubs_count": len(clubs),
                "clubs": clubs,
                "competition_data": data.get('competition', {}),
                "scraped_at": datetime.now().isoformat()
            })
        
        self.log(f"✅ Found {len(clubs)} clubs in {competition_name}", "SUCCESS")
        self.stats["total_clubs"] += len(clubs)
        
        return clubs, competition_name, used_cache
    
    async def get_players_for_club(self, club_id: str, club_name: str, league_code: str, competition_name: str):
        """Pobiera graczy dla danego klubu"""
        self.log(f"👥 Getting players for club: {club_name}")
        
        # Sprawdź czy dane już istnieją w scraped_data
        if self.check_existing_data("clubs_players", club_id):
            self.log(f"⏭️ Data already exists for club {club_name}, skipping save to scraped_data", "SKIP")
            self.stats["skipped_existing_data"] += 1
            
            # Ale nadal pobierz z cache dla statystyk
            data, used_cache = await self.request_with_cache(
                f"clubs/{club_id}/players",
                "clubs_players",
                club_id
            )
            
            if not data:
                self.log(f"❌ Failed to get players for {club_name}", "ERROR")
                return [], used_cache
            
            players = data.get('players', [])
            self.log(f"✅ Found {len(players)} players in {club_name} (existing data)", "SUCCESS")
            self.stats["total_players"] += len(players)
            
            return players, used_cache
        
        # Pobierz dane z API/cache
        data, used_cache = await self.request_with_cache(
            f"clubs/{club_id}/players",
            "clubs_players",
            club_id
        )
        
        if not data:
            self.log(f"❌ Failed to get players for {club_name}", "ERROR")
            return [], used_cache
        
        players = data.get('players', [])
        
        # Pobierz datę z cache file (data pobrania z API)
        cache_path = self.get_cache_path("clubs_players", club_id)
        data_fetch_date = None
        
        if cache_path.exists():
            try:
                # Pobierz datę z pliku cache
                cache_data = self.load_cache(cache_path)
                if cache_data and 'updatedAt' in cache_data:
                    data_fetch_date = cache_data['updatedAt']
                else:
                    # Fallback: data modyfikacji pliku cache
                    timestamp = os.path.getmtime(cache_path)
                    data_fetch_date = datetime.fromtimestamp(timestamp).isoformat()
            except Exception as e:
                self.log(f"⚠️ Could not get fetch date from cache: {e}", "WARNING")
                data_fetch_date = datetime.now().isoformat()
        else:
            # Jeśli nie ma cache, użyj aktualnej daty
            data_fetch_date = datetime.now().isoformat()
        
        # Zapisz nowe dane do scraped_data z datą pobrania
        if players:
            data_path = self.get_data_path("clubs_players", club_id, club_name)
            self.save_data(data_path, {
                "club_id": club_id,
                "club_name": club_name,
                "league_code": league_code,
                "competition_name": competition_name,
                "players_count": len(players),
                "players": players,
                "data_fetch_date": data_fetch_date,  # Data pobrania z API
                "scraped_at": datetime.now().isoformat()  # Data zapisania do scraped_data
            })
    
        self.log(f"✅ Found {len(players)} players in {club_name}", "SUCCESS")
        self.stats["total_players"] += len(players)
        
        return players, used_cache
    
    async def run(self):
        """Main execution - przetwarzanie wszystkich lig z leagues.csv"""
        self.stats["start_time"] = datetime.now()
        self.log("🚀 Starting leagues scraper...")
        
        if not self.league_codes:
            self.log("❌ No league codes found!", "ERROR")
            return
        
        self.log(f"📋 Processing {len(self.league_codes)} leagues from leagues.csv")
        
        # Process each league
        for i, league_code in enumerate(self.league_codes, 1):
            self.log(f"\n🏆 PROCESSING LEAGUE {i}/{len(self.league_codes)}: {league_code}")
            
            # Get clubs for this league
            clubs_result = await self.get_clubs_for_league(league_code)
            
            if not clubs_result or len(clubs_result) != 3:
                self.log(f"⚠️ No clubs found for league {league_code}", "WARNING")
                continue
            
            clubs, competition_name, used_cache = clubs_result
            
            # Opóźnienie tylko jeśli nie użyliśmy cache
            await self.delay_if_needed(used_cache)
            
            if not clubs:
                self.log(f"⚠️ No clubs found for league {league_code}", "WARNING")
                continue
            
            # Get players for each club in this league
            for j, club in enumerate(clubs, 1):
                self.log(f"📍 Club {j}/{len(clubs)}: {club.get('name', 'Unknown')}")
                
                players_result = await self.get_players_for_club(
                    club.get('id', ''), 
                    club.get('name', 'Unknown'), 
                    league_code, 
                    competition_name
                )
                
                if len(players_result) == 2:
                    players, club_used_cache = players_result
                    # Opóźnienie tylko jeśli nie użyliśmy cache
                    await self.delay_if_needed(club_used_cache)
                
                # Progress update every 5 clubs or at the end
                if j % 5 == 0 or j == len(clubs):
                    cache_total = self.stats['cache_hits'] + self.stats['cache_misses']
                    cache_ratio = f"{self.stats['cache_hits']}/{cache_total}" if cache_total > 0 else "0/0"
                    self.log(f"📊 Progress: {j}/{len(clubs)} clubs | Cache hits: {cache_ratio} | Skipped: {self.stats['skipped_existing_data']}")
            
            self.stats["leagues_processed"] += 1
            
            # League summary
            self.log(f"🏁 League {league_code} completed: {len(clubs)} clubs processed")
            
            # Overall progress
            if i % 5 == 0 or i == len(self.league_codes):
                self.log(f"🌍 Overall progress: {i}/{len(self.league_codes)} leagues processed")
        
        # Final summary
        await self.create_summary()
    
    async def create_summary(self):
        """Create final summary"""
        self.stats["end_time"] = datetime.now()
        elapsed = (self.stats["end_time"] - self.stats["start_time"]).total_seconds()
        
        summary = {
            "scraping_summary": {
                "start_time": self.stats["start_time"].isoformat(),
                "end_time": self.stats["end_time"].isoformat(),
                "elapsed_seconds": elapsed,
                "elapsed_minutes": elapsed / 60,
                "elapsed_hours": elapsed / 3600
            },
            "cache_statistics": {
                "cache_hits": self.stats["cache_hits"],
                "cache_misses": self.stats["cache_misses"],
                "cache_hit_ratio": f"{self.stats['cache_hits'] / (self.stats['cache_hits'] + self.stats['cache_misses']) * 100:.1f}%" if (self.stats['cache_hits'] + self.stats['cache_misses']) > 0 else "N/A",
                "skipped_existing_data": self.stats["skipped_existing_data"]
            },
            "data_statistics": {
                "leagues_processed": self.stats["leagues_processed"],
                "total_leagues_in_csv": len(self.league_codes),
                "total_clubs": self.stats["total_clubs"],
                "total_players": self.stats["total_players"],
                "successful_requests": self.stats["successful_requests"],
                "failed_requests": self.stats["failed_requests"]
            },
            "league_codes_processed": self.league_codes[:self.stats["leagues_processed"]]
        }
        
        summary_path = self.data_dir / f"LEAGUES_SUMMARY_{datetime.now().strftime('%Y%m%d_%H%M%S')}.json"
        self.save_data(summary_path, summary)
        
        # Print report
        self.log("\n" + "="*70)
        self.log("🎉 LEAGUES SCRAPING COMPLETED!", "SUCCESS")
        self.log("="*70)
        self.log(f"📋 Total leagues in CSV: {len(self.league_codes)}")
        self.log(f"✅ Leagues processed: {self.stats['leagues_processed']}")
        self.log(f"🏛️ Total clubs: {self.stats['total_clubs']}")
        self.log(f"👥 Total players: {self.stats['total_players']}")
        self.log(f"💾 Cache hits: {self.stats['cache_hits']}")
        self.log(f"🌐 New requests: {self.stats['cache_misses']}")
        self.log(f"⏭️ Skipped existing data: {self.stats['skipped_existing_data']}")
        self.log(f"✅ Successful requests: {self.stats['successful_requests']}")
        self.log(f"❌ Failed requests: {self.stats['failed_requests']}")
        self.log(f"⏱️ Total time: {elapsed/60:.1f} minutes ({elapsed/3600:.1f} hours)")
        
        if self.stats['cache_hits'] + self.stats['cache_misses'] > 0:
            cache_percentage = (self.stats['cache_hits'] / (self.stats['cache_hits'] + self.stats['cache_misses'])) * 100
            self.log(f"💾 Cache efficiency: {cache_percentage:.1f}%")
        
        self.log("="*70)
        self.log("📁 DATA ORGANIZATION:")
        self.log(f"   📁 {self.cache_dir}/ - Cached API responses")
        self.log(f"   📁 {self.data_dir}/ - Final organized data")
        self.log(f"      ├── competitions_clubs/ - League → clubs data")
        self.log(f"      └── clubs_players/ - Club → players data")
        self.log("="*70)
        self.log("🎯 OPTIMIZATIONS APPLIED:")
        self.log("   ⏭️ Skip saving duplicate data to scraped_data")
        self.log("   🚀 No delays when using cache hits")
        self.log("   ⏱️ Delays only for real Transfermarkt requests")
        self.log("="*70)

async def main():
    scraper = LeaguesScraper()
    
    print("🔥 OPTIMIZED LEAGUES SCRAPER - All leagues from leagues.csv")
    print("="*70)
    print("✨ BASED ON UNIFIED SCRAPER with OPTIMIZATIONS:")
    print("   📁 cache/ - All cached API responses")
    print("   📁 scraped_data/ - Final organized data")
    print("      ├── competitions_clubs/ - League clubs data")
    print("      └── clubs_players/ - Club players data")
    print("="*70)
    print("🎯 ENDPOINT USED: /competitions/{league_code}/clubs")
    print("📋 SOURCE: leagues.csv file")
    print("="*70)
    print("🚀 OPTIMIZATIONS:")
    print("  • ⏭️ Skip saving duplicate data to scraped_data")
    print("  • 🚀 No delays when using cache (instant)")
    print("  • ⏱️ Delays 25-40s only for real Transfermarkt requests")
    print("  • 💾 Smart duplicate detection across scraped_data")
    print("="*70)
    print("Features:")
    print("  • Wszystkie kody lig z leagues.csv")
    print("  • Smart caching z 24-godzinnym cache")
    print("  • Automatyczne retry przy błędach")
    print("  • Intelligent duplicate prevention")
    print("  • Ta sama organizacja folderów co unified_scraper")
    print("="*70)
    print(f"📋 Found {len(scraper.league_codes)} league codes:")
    
    # Pokaż pierwsze 10 kodów
    for i, code in enumerate(scraper.league_codes[:10]):
        print(f"  {i+1:2d}. {code}")
    
    if len(scraper.league_codes) > 10:
        print(f"  ... and {len(scraper.league_codes) - 10} more")
    
    print("="*70)
    
    if not scraper.league_codes:
        print("❌ No league codes found in leagues.csv!")
        return
    
    try:
        await scraper.run()
    except KeyboardInterrupt:
        print("\n⛔ Scraping interrupted by user")
    except Exception as e:
        print(f"\n❌ Unexpected error: {e}")
        import traceback
        traceback.print_exc()

if __name__ == "__main__":
    asyncio.run(main())