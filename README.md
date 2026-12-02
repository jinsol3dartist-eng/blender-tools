# Blender Tools

Small, focused Blender add-ons for everyday scene work, made by a 3D artist for 3D artists.

| Add-on | What it does | Panel |
|---|---|---|
| **Scene Tidy** | Clean up a messy scene in one click: rename objects, sort them into collections, purge unused materials | Sidebar (N) → **Tidy** |
| **Scale Check** | See the real-world size of your selection and drop in a human reference figure | Sidebar (N) → **Scale** |

Requires **Blender 4.2 or newer**. License: **GPL-3.0-or-later**.

[한국어 설명은 아래에 있어요 ↓](#한국어)

---

## Install

1. Download the zip for the add-on you want from [Releases](../../releases/latest).
   (Do **not** unzip it.)
2. In Blender: **Edit → Preferences → Get Extensions**, open the **▾** menu at the top right, choose **Install from Disk…**, and pick the zip.
3. Open the 3D Viewport sidebar with **N** and find the **Tidy** or **Scale** tab.

## Scene Tidy

- **Rename**: `Cube.001` → `GEO_Cube_02`. Adds a type prefix (`GEO`, `CRV`, `TXT`, `LGT`, `CAM`, `EMP`, `RIG`, …) and a padded number.
  - *Only Default Names* (on by default) touches only objects still named `Cube`, `Plane.001`, `Empty`… so your hand-picked names stay.
  - Optionally renames the object's data (mesh, light, camera) as well, when it is not shared.
- **Organize by Type**: moves objects into `Geometry`, `Lights`, `Cameras`, `Empties`… collections. Children stay with their parent. Empty collections are removed.
- **Purge Unused Materials**: deletes materials no object uses (materials with a Fake User are kept). Can also remove empty material slots.
- **Tidy Everything**: runs all three. One **Ctrl+Z** undoes the whole thing.

## Scale Check

- Shows **width × depth × height** of the selection in scene units, plus how many people tall it is.
- **Show in Viewport** draws the bounding box and dimensions over the 3D view.
- **Add Human Reference**: 170 / 180 / 160 cm adult, 120 cm child, or a custom height. Placed next to the selection, excluded from renders, collected in a `Scale_Refs` collection, and removed with one click.
- **Unit warning**: if the scene isn't Metric with Unit Scale 1.0, a warning appears with a one-click fix.

## Feedback

Found a bug or have an idea? Please open an [issue](../../issues). Pull requests are welcome.

---

## 한국어

일상적인 씬 작업을 돕는 작은 Blender 애드온 모음이에요. 3D 아티스트가 직접 쓰려고 만들었어요.

| 애드온 | 기능 | 위치 |
|---|---|---|
| **Scene Tidy** | 이름 정리, 타입별 컬렉션 정리, 안 쓰는 머티리얼 삭제를 한 번에 | N 패널 → **Tidy** |
| **Scale Check** | 선택한 물체의 실제 크기 표시와 사람 더미 추가 | N 패널 → **Scale** |

**Blender 4.2 이상**에서 작동해요. 라이선스: **GPL-3.0-or-later**.

### 설치

1. [Releases](../../releases/latest)에서 원하는 애드온 zip을 내려받아요. (압축은 풀지 마세요.)
2. Blender에서 **Edit → Preferences → Get Extensions**를 열고, 오른쪽 위 **▾** 메뉴에서 **Install from Disk…**를 눌러 zip을 고르세요.
3. 3D 뷰포트에서 **N**을 눌러 **Tidy** 또는 **Scale** 탭을 열면 돼요.

### Scene Tidy

- **Rename**: `Cube.001` → `GEO_Cube_02`처럼 타입 접두어와 번호를 붙여요. 기본값으로는 `Cube`, `Plane.001` 같은 기본 이름만 바꾸고, 직접 지은 이름은 그대로 둬요. 메시·라이트·카메라 데이터 이름도 함께 바꿀 수 있어요(공유 데이터는 제외).
- **Organize by Type**: Geometry / Lights / Cameras / Empties 등 컬렉션으로 옮겨요. 자식 오브젝트는 부모를 따라가고, 빈 컬렉션은 지워요.
- **Purge Unused Materials**: 아무도 안 쓰는 머티리얼을 지워요(Fake User는 유지). 빈 머티리얼 슬롯도 지울 수 있어요.
- **Tidy Everything**: 세 가지를 한 번에 실행해요. **Ctrl+Z** 한 번이면 전부 되돌아가요.

### Scale Check

- 선택한 물체의 **가로 × 세로 × 높이**를 실제 단위로 보여 주고, 사람 몇 명 키인지도 알려 줘요.
- **Show in Viewport**를 켜면 뷰포트에 바운딩 박스와 치수가 표시돼요.
- **Add Human Reference**: 170 / 180 / 160cm 성인, 120cm 아이, 직접 입력. 선택한 물체 옆에 서고, 렌더에서는 빠지며, `Scale_Refs` 컬렉션에 모여서 한 번에 지울 수 있어요.
- **단위 경고**: 씬이 Metric·Unit Scale 1.0이 아니면 경고와 함께 원클릭 수정 버튼이 나와요.

### 피드백

버그나 아이디어가 있으면 [Issues](../../issues)에 남겨 주세요. PR도 환영해요.
