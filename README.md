# 세이브밀 Streamlit 배포용 파일

이 폴더의 **내용 전체**를 GitHub 저장소 최상위에 올린 뒤 Streamlit Community Cloud에서 배포하세요.

## GitHub에 올릴 파일

- `save meal2.py`
- `cooking_controls.py`
- `requirements.txt`
- `components/`
- 4개 메뉴 CSV 파일
- 20개 메뉴 폴더와 각 메뉴의 이미지·음성 파일

CSV와 미디어 폴더는 앱이 실행될 때 사용하므로 함께 올려야 합니다.

## Streamlit 배포

1. GitHub에 저장소를 만들고 이 폴더 안의 파일과 폴더를 저장소 최상위에 업로드합니다.
2. [Streamlit Community Cloud](https://share.streamlit.io/)에서 **Create app**을 선택합니다.
3. 저장소와 브랜치를 선택하고 **Main file path**에 `save meal2.py`를 입력합니다.
4. **Deploy**를 선택합니다.

## 로컬 실행

```bash
python -m pip install -r requirements.txt
python -m streamlit run "save meal2.py"
```

저장소를 공개로 설정하면 소스 코드, 레시피 데이터, 이미지와 음성 파일도 공개됩니다. 업로드 전에 공개해도 되는 자료인지 확인하세요.
