import os
import requests
import re
import time
from bs4 import BeautifulSoup
from tqdm import tqdm

# ==============================================================================
# [설정] 사용자 환경 설정
# ==============================================================================
# 1. 파일 저장 경로
BASE_DOWNLOAD_PATH = "C:/KICE_Past_Papers"

# 2. 다운로드 대상 학년도 (시작 ~ 끝)
# 주의: 수능은 시험 치는 해 + 1년이 '학년도'입니다. (예: 2024년 11월 시행 -> 2025학년도)
# 2006년 시행(2007학년도) ~ 2025년 시행(2026학년도) 데이터를 원하신다면 아래처럼 설정하세요.
START_YEAR_IS = 2007 
END_YEAR_IS = 2026

# ==============================================================================
# [로직] KICE 크롤러
# ==============================================================================
BASE_URL = "https://www.suneung.re.kr"
LIST_URL = f"{BASE_URL}/boardCnts/list.do"
DOWNLOAD_URL = f"{BASE_URL}/boardCnts/fileDown.do"

HEADERS = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36"
}

def clean_filename(title):
    """파일명으로 사용할 수 없는 특수문자 제거"""
    return re.sub(r'[\\/*?:"<>|]', "", title).strip()

def download_file(file_id, save_path, file_desc):
    """파일 ID를 이용해 다운로드"""
    if os.path.exists(save_path):
        # print(f"   [패스] 이미 존재함: {file_desc}")
        return

    try:
        # KICE 다운로드 파라미터
        params = {'fileSeq': file_id}
        
        response = requests.get(DOWNLOAD_URL, headers=HEADERS, params=params, stream=True, verify=False)
        
        if response.status_code != 200:
            print(f"   [실패] HTTP {response.status_code}")
            return

        total_size = int(response.headers.get('content-length', 0))
        
        with tqdm(desc=file_desc, total=total_size, unit='iB', unit_scale=True, unit_divisor=1024, leave=False, ncols=80) as bar:
            with open(save_path, 'wb') as file:
                for data in response.iter_content(1024):
                    file.write(data)
                    bar.update(len(data))
    except Exception as e:
        print(f"   [오류] {e}")

def main():
    # SSL 경고 숨김 (KICE 등 공공기관 사이트 접속 시 자주 발생)
    requests.packages.urllib3.disable_warnings(requests.packages.urllib3.exceptions.InsecureRequestWarning)

    if not os.path.exists(BASE_DOWNLOAD_PATH):
        os.makedirs(BASE_DOWNLOAD_PATH)
        print(f"[폴더 생성] {BASE_DOWNLOAD_PATH}")

    print(f"▶ 한국교육과정평가원(KICE) 수능 기출문제 다운로드를 시작합니다.")
    print(f"▶ 대상 학년도: {START_YEAR_IS} ~ {END_YEAR_IS}학년도\n")

    page = 1
    
    while True:
        print(f"\n[페이지 {page} 검색 중...]")
        
        # 목록 페이지 요청 파라미터
        params = {
            "boardID": "1500234", # 기출문제 게시판 ID
            "m": "0403",
            "s": "suneung",
            "page": page
        }

        try:
            response = requests.get(LIST_URL, headers=HEADERS, params=params, verify=False)
            soup = BeautifulSoup(response.text, 'html.parser')
            
            # 게시물 테이블 행(tr) 가져오기
            rows = soup.select('table.wb tbody tr')
            
            if not rows:
                print("더 이상 게시물이 없습니다. 종료합니다.")
                break

            processed_count = 0
            
            for row in rows:
                cols = row.select('td')
                if len(cols) < 5: continue

                # 데이터 추출
                # [번호, 학년도, 영역, 제목, 등록일, 조회, 파일] 순서
                year_text = cols[1].get_text(strip=True) # 학년도 (예: 2026)
                subject = cols[2].get_text(strip=True)   # 영역 (예: 국어)
                
                # 학년도 숫자 변환 및 필터링
                try:
                    year = int(year_text)
                except:
                    continue # 학년도가 숫자가 아니면 패스

                # 설정한 기간 벗어나면 스킵
                if year < START_YEAR_IS:
                    print(f"   -> 설정된 기간 이전 데이터({year}학년도) 도달. 종료합니다.")
                    return # 과거 데이터부터 나오므로 더 이상 볼 필요 없음 (정렬 순서에 따라 다를 수 있음)
                
                if year > END_YEAR_IS:
                    continue # 아직 도달 안했으면 패스

                processed_count += 1
                
                # 파일 저장 폴더 생성 (예: C:/KICE/2026)
                year_dir = os.path.join(BASE_DOWNLOAD_PATH, str(year))
                if not os.path.exists(year_dir):
                    os.makedirs(year_dir)

                print(f"   [{year}학년도 {subject}] 확인 중...")

                # 파일 다운로드 링크 찾기 (마지막 컬럼)
                file_links = cols[-1].select('a')
                
                for link in file_links:
                    onclick_attr = link.get('onclick', '')
                    file_title = link.get('title', '') # 예: 국어영역_문제지.pdf
                    
                    # fn_fileDown('ID') 패턴에서 ID 추출
                    match = re.search(r"fn_fileDown\('([^']+)'\)", onclick_attr)
                    
                    if match and file_title:
                        file_id = match.group(1)
                        
                        # 파일명 정리
                        safe_filename = clean_filename(file_title)
                        # 파일명에 과목이나 연도가 없으면 붙여주기 (선택사항)
                        final_filename = f"[{year}_{subject}] {safe_filename}"
                        
                        save_path = os.path.join(year_dir, final_filename)
                        
                        download_file(file_id, save_path, safe_filename)

            # 한 페이지에 유효한 데이터가 하나도 없는데, 
            # 루프가 끝나지 않았다면(범위 밖이라 스킵된 경우 등) 페이지 증가
            page += 1
            time.sleep(0.5) # 서버 부하 방지

        except Exception as e:
            print(f"[오류] 페이지 처리 중 에러 발생: {e}")
            break

    print("\n[완료] 모든 다운로드가 끝났습니다.")

if __name__ == "__main__":
    main()