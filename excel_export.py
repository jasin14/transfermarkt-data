import json
import os
from datetime import datetime
from openpyxl import Workbook
from openpyxl.styles import Font, Alignment
import re

def load_competitions():
    """Ładuje dane o ligach z folderu competitions_clubs"""
    competitions = {}
    competitions_path = "scraped_data/competitions_clubs"
    
    for filename in os.listdir(competitions_path):
        if filename.endswith('.json'):
            filepath = os.path.join(competitions_path, filename)
            with open(filepath, 'r', encoding='utf-8') as f:
                data = json.load(f)
                league_code = data.get('code')
                if league_code:
                    competitions[league_code] = {
                        'name': data.get('name', league_code),
                        'code': league_code
                    }
    
    return competitions

def load_clubs_players():
    """Ładuje dane o piłkarzach z folderu clubs_players"""
    clubs_players = []
    clubs_path = "scraped_data/clubs_players"
    
    for filename in os.listdir(clubs_path):
        if filename.endswith('.json'):
            filepath = os.path.join(clubs_path, filename)
            try:
                with open(filepath, 'r', encoding='utf-8') as f:
                    data = json.load(f)
                    clubs_players.append(data)
            except Exception as e:
                print(f"Błąd przy ładowaniu {filename}: {e}")
    
    return clubs_players

def extract_year_from_date(date_str):
    """Wyciąga rok z daty w różnych formatach"""
    if not date_str:
        return ""
    
    # Próbuj różne formaty dat
    for fmt in ['%Y-%m-%d', '%d.%m.%Y', '%m/%d/%Y', '%Y']:
        try:
            return datetime.strptime(str(date_str), fmt).year
        except ValueError:
            continue
    
    # Jeśli nie udało się sparsować, spróbuj wyciągnąć rok regex
    year_match = re.search(r'\b(19|20)\d{2}\b', str(date_str))
    if year_match:
        return int(year_match.group())
    
    return ""

def format_nationalities(nationalities):
    """Formatuje listę narodowości do stringu oddzielonego przecinkami"""
    if not nationalities:
        return ""
    if isinstance(nationalities, list):
        return ", ".join(str(n) for n in nationalities if n)
    return str(nationalities)

def create_transfermarkt_url(name, player_id):
    """Tworzy URL do profilu na transfermarkt"""
    if not name or not player_id:
        return ""
    
    # Zamień spacje na myślniki i zmień na małe litery
    formatted_name = name.lower().replace(' ', '-')
    # Usuń znaki specjalne pozostawiając tylko litery, cyfry i myślniki
    formatted_name = re.sub(r'[^a-z0-9\-]', '', formatted_name)
    
    return f"https://www.transfermarkt.pl/{formatted_name}/profil/spieler/{player_id}"

def create_excel_export():
    """Tworzy eksport do Excela z wieloma arkuszami"""
    print("Ładowanie danych o ligach...")
    competitions = load_competitions()
    
    print("Ładowanie danych o piłkarzach...")
    clubs_players = load_clubs_players()
    
    # Tworzenie workbooka
    wb = Workbook()
    wb.remove(wb.active)  # Usuń domyślny arkusz
    
    # Grupowanie piłkarzy według league_code
    players_by_league = {}
    
    for club_data in clubs_players:
        league_code = club_data.get('league_code')
        if not league_code:
            continue
            
        if league_code not in players_by_league:
            players_by_league[league_code] = []
        
        club_name = club_data.get('club_name', 'Nieznany klub')
        players = club_data.get('players', [])
        data_fetch_date = club_data.get('data_fetch_date', '')  # Data pobrania z API
        
        for player in players:
            player_data = {
                'name': player.get('name', ''),
                'nationality': format_nationalities(player.get('nationality', [])),
                'club_name': club_name,
                'position': player.get('position', ''),
                'birth_year': extract_year_from_date(player.get('dateOfBirth')),
                'contract': player.get('contract', ''),
                'marketValue': player.get('marketValue', ''),
                'dateOfBirth': player.get('dateOfBirth', ''),
                'age': player.get('age', ''),
                'foot': player.get('foot', ''),
                'signedFrom': player.get('signedFrom', ''),
                'joinedOn': player.get('joinedOn', ''),
                'height': player.get('height', ''),
                'transfermarkt_url': create_transfermarkt_url(player.get('name', ''), player.get('id', '')),
                'data_fetch_date': data_fetch_date  # Data pobrania danych
            }
            players_by_league[league_code].append(player_data)
    
    # Tworzenie arkuszy dla każdej ligi - sortujemy alfabetycznie po league_code
    headers = [
        'Imię i nazwisko', 'Narodowości', 'Klub', 'Pozycja', 'Rok urodzenia',
        'Data kontraktu', 'Wartość rynkowa', 'Data urodzenia', 'Wiek', 'Noga',
        'Poprzedni klub', 'Data dołączenia', 'Wzrost', 'URL Transfermarkt', 'Data pobrania danych'
    ]
    
    # Sortowanie league_codes alfabetycznie
    sorted_league_codes = sorted(players_by_league.keys())
    
    for league_code in sorted_league_codes:
        players = players_by_league[league_code]
        if not players:
            continue
            
        # Nazwa arkusza (max 31 znaków w Excelu)
        competition_name = competitions.get(league_code, {}).get('name', league_code)
        sheet_name = league_code[:31] if len(league_code) <= 31 else league_code[:28] + "..."
        
        print(f"Tworzenie arkusza: {sheet_name} ({len(players)} piłkarzy)")
        
        ws = wb.create_sheet(title=sheet_name)
        
        # Dodanie nagłówków
        for col, header in enumerate(headers, 1):
            cell = ws.cell(row=1, column=col, value=header)
            cell.font = Font(bold=True)
            cell.alignment = Alignment(horizontal='center')
        
        # Dodanie danych piłkarzy
        for row, player in enumerate(players, 2):
            ws.cell(row=row, column=1, value=player['name'])
            ws.cell(row=row, column=2, value=player['nationality'])
            ws.cell(row=row, column=3, value=player['club_name'])
            ws.cell(row=row, column=4, value=player['position'])
            ws.cell(row=row, column=5, value=player['birth_year'])
            ws.cell(row=row, column=6, value=player['contract'])
            ws.cell(row=row, column=7, value=player['marketValue'])
            ws.cell(row=row, column=8, value=player['dateOfBirth'])
            ws.cell(row=row, column=9, value=player['age'])
            ws.cell(row=row, column=10, value=player['foot'])
            ws.cell(row=row, column=11, value=player['signedFrom'])
            ws.cell(row=row, column=12, value=player['joinedOn'])
            ws.cell(row=row, column=13, value=player['height'])
            ws.cell(row=row, column=14, value=player['transfermarkt_url'])
            ws.cell(row=row, column=15, value=player['data_fetch_date'])
        
        # Automatyczne dopasowanie szerokości kolumn
        for column in ws.columns:
            max_length = 0
            column_letter = column[0].column_letter
            for cell in column:
                try:
                    if len(str(cell.value)) > max_length:
                        max_length = len(str(cell.value))
                except:
                    pass
            adjusted_width = min(max_length + 2, 50)
            ws.column_dimensions[column_letter].width = adjusted_width
    
    # Zapisanie pliku
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    filename = f"transfermarkt_players_export_{timestamp}.xlsx"
    wb.save(filename)
    
    print(f"\nEksport zakończony! Plik zapisany jako: {filename}")
    print(f"Liczba arkuszy: {len(wb.worksheets)}")
    
    # Statystyki
    total_players = sum(len(players) for players in players_by_league.values())
    print(f"Łączna liczba piłkarzy: {total_players}")

if __name__ == "__main__":
    create_excel_export()