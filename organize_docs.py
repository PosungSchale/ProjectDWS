import os
import shutil
import zipfile
import re

DOCS_DIR = "docs"

def organize_and_unzip():
    """
    1. docs 폴더 바로 아래에 있는 PDF 파일들을 연도별 폴더로 이동합니다.
       (파일명에 연도가 없으면 'Uncategorized' 폴더로 이동)
    2. 각 연도 폴더 내의 zip 파일을 찾아 압축을 해제합니다.
    """
    if not os.path.exists(DOCS_DIR):
        print(f"'{DOCS_DIR}' 폴더가 존재하지 않습니다.")
        return

    print("=== PDF 파일 정리 및 ZIP 압축 해제 시작 ===")

    # 1. Root PDF 파일 정리
    for filename in os.listdir(DOCS_DIR):
        file_path = os.path.join(DOCS_DIR, filename)
        
        # 파일이고 PDF인 경우
        if os.path.isfile(file_path) and filename.lower().endswith('.pdf'):
            # 파일명에서 연도 추출 (20xx)
            match = re.search(r'20\d{2}', filename)
            if match:
                year = match.group(0)
            else:
                year = "Uncategorized"
            
            year_dir = os.path.join(DOCS_DIR, year)
            if not os.path.exists(year_dir):
                os.makedirs(year_dir)
            
            new_path = os.path.join(year_dir, filename)
            try:
                shutil.move(file_path, new_path)
                print(f"[이동] {filename} -> {year}/{filename}")
            except Exception as e:
                print(f"[오류] 이동 실패 {filename}: {e}")

    # 2. 하위 폴더 내 ZIP 파일 처리
    for root, dirs, files in os.walk(DOCS_DIR):
        for filename in files:
            if filename.lower().endswith('.zip'):
                zip_path = os.path.join(root, filename)
                print(f"[발견] ZIP 파일: {zip_path}")
                
                try:
                    # 압축 해제
                    with zipfile.ZipFile(zip_path, 'r') as zip_ref:
                        for file_info in zip_ref.infolist():
                            try:
                                # 파일명 인코딩 보정
                                # ZIP 규격상 UTF-8 플래그(0x800)가 없으면 CP437로 간주됨
                                # 한글 윈도우에서 압축한 경우 CP949일 가능성이 높음
                                if not (file_info.flag_bits & 0x800):
                                    try:
                                        # CP437로 잘못 해석된 것을 다시 바이트로 돌리고 CP949로 디코딩
                                        # euc-kr보다 cp949가 더 넓은 범위(믜, 샾 등)를 지원함
                                        new_name = file_info.filename.encode('cp437').decode('cp949')
                                        file_info.filename = new_name
                                    except (UnicodeEncodeError, UnicodeDecodeError):
                                        # 변환 실패 시 원본 유지
                                        pass

                                # 압축 해제
                                zip_ref.extract(file_info, root)
                                
                            except Exception as inner_e:
                                print(f"  - [경고] 개별 파일 추출 실패 ({file_info.filename}): {inner_e}")
                            
                    print(f"[해제] {filename} 압축 해제 완료")
                    
                    # (선택사항) 압축 파일 삭제를 원하면 아래 주석 해제
                    # os.remove(zip_path)
                    
                except Exception as e:
                    print(f"[오류] ZIP 처리 실패 {filename}: {e}")

    print("=== 작업 완료 ===")

if __name__ == "__main__":
    organize_and_unzip()
