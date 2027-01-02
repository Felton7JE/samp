import os
import re

# 1. Uncomment ScrCreateObject in net/scriptrpc.cpp
p = "app/src/main/cpp/samp/net/scriptrpc.cpp"
s = open(p, encoding="utf-8", errors="ignore").read()
i = s.find("void ScrCreateObject(")
if i != -1:
    j = s.find("void ScrDestroyObject(", i)
    block = s[i:j].replace("/*", "", 1)
    k = block.rfind("*/")
    if k != -1:
        block = block[:k] + block[k + 2 :]
    open(p, "w", encoding="utf-8").write(s[:i] + block + s[j:])

# 2. Implement CObject::CObject and CObject::~CObject in game/object.cpp
p2 = "app/src/main/cpp/samp/game/object.cpp"
o = open(p2, encoding="utf-8", errors="ignore").read()
if "#include <unistd.h>" not in o:
    o = "#include <unistd.h>\n" + o
old_ctor = """CObject::CObject(int iModel, CVector vecPos, CVector vecRot, float fDrawDistance, uint8_t bAttached)
{

}
CObject::~CObject()
{

}"""
new_ctor = """CObject::CObject(int iModel, CVector vecPos, CVector vecRot, float fDrawDistance, uint8_t bAttached)
{
\tm_pEntity = nullptr;
\tm_dwGTAId = 0;
\tm_iModel = iModel;
\tm_byteMoving = 0;
\tm_bNeedRotate = false;
\tm_bAttachedToPed = false;
\tm_bForceRender = false;
\tm_AttachedVehicleID = 0xFFFF;
\tm_AttachedObjectID = 0xFFFF;
\tm_bSyncRotation = false;
\tm_bHasMaterial = false;
\tm_bHasMaterialText = false;
\tm_MaterialTextIndex = 0;
\tfor (int i = 0; i < 16; i++) {
\t\tm_MaterialTexture[i] = 0;
\t\tm_dwMaterialColor[i] = 0;
\t\tm_MaterialTextTexture[i] = 0;
\t\tm_iMaterialType[i] = 0;
\t\tm_szMaterialText[i] = nullptr;
\t}
\tm_vecRotation = vecRot;
\tif (!pGame->IsModelLoaded(iModel)) {
\t\tpGame->RequestModel(iModel);
\t\tpGame->LoadRequestedModels();
\t\tint tries = 0;
\t\twhile (!pGame->IsModelLoaded(iModel) && tries++ < 50) { usleep(1000); }
\t\tif (!pGame->IsModelLoaded(iModel)) return;
\t}
\tScriptCommand(&create_object, iModel, vecPos.x, vecPos.y, vecPos.z, &m_dwGTAId);
\tif (m_dwGTAId) {
\t\tm_pEntity = reinterpret_cast<CPhysical*>(GamePool_Object_GetAt(m_dwGTAId));
\t\tif (m_pEntity) {
\t\t\tInstantRotate(vecRot.x, vecRot.y, vecRot.z);
\t\t}
\t}
}
CObject::~CObject()
{
\tfor (int i = 0; i < 16; i++) {
\t\tm_MaterialTexture[i] = 0;
\t\tm_MaterialTextTexture[i] = 0;
\t\tif (m_szMaterialText[i]) { delete[] m_szMaterialText[i]; m_szMaterialText[i] = nullptr; }
\t}
\tif (m_dwGTAId && GamePool_Object_GetAt(m_dwGTAId)) {
\t\tScriptCommand(&destroy_object, m_dwGTAId);
\t}
\tm_pEntity = nullptr;
\tm_dwGTAId = 0;
}"""
assert old_ctor in o, "old_ctor not found in object.cpp"
o = o.replace(old_ctor, new_ctor, 1)
# Do NOT call RwTextureDestroy on shared texdb textures in CObject::SetMaterial (causes double-free / Scudo corruption!)
o = o.replace(
    "RwTextureDestroy(reinterpret_cast<RwTexture *>(m_MaterialTexture[iMaterialIndex]));",
    "// shared texdb texture: never destroy",
    1,
)
open(p2, "w", encoding="utf-8").write(o)

# 3. Avoid SIGILL in MaterialTextGenerator::Generate (RwCameraClear offset mismatch in 2.11)
p3 = "app/src/main/cpp/samp/game/materialtextgenerator.cpp"
m = open(p3, encoding="utf-8", errors="ignore").read()
target_gen = "RwTexture* MaterialTextGenerator::Generate(const char* text, int size, int font_size, bool bold, uint32_t font_color, uint32_t background_color, int alignment)\n{"
if target_gen in m:
    m = m.replace(target_gen, target_gen + "\n\treturn nullptr;", 1)
    open(p3, "w", encoding="utf-8").write(m)

# 4. Fix /gps checkpoint marker color (1005 -> 0 RED) and ensure HUD radar colors 0/11/12 are bright red
p4 = "app/src/main/cpp/samp/game/game.cpp"
g = open(p4, encoding="utf-8", errors="ignore").read()
g = g.replace(
    "CGame::CreateRadarMarkerIcon(uint8_t byteType, float fPosX, float fPosY, float fPosZ, uint32_t dwColor, uint8_t byteStyle)\n{",
    "CGame::CreateRadarMarkerIcon(uint8_t byteType, float fPosX, float fPosY, float fPosZ, uint32_t dwColor, uint8_t byteStyle)\n{\n\tif (dwColor == 1005) dwColor = 0;",
    1,
)
open(p4, "w", encoding="utf-8").write(g)

p5 = "app/src/main/cpp/samp/game/radarcolors.cpp"
r = open(p5, encoding="utf-8", errors="ignore").read()
r = r.replace("0xFF8C13FF,", "0xFF0000FF,", 1)
r = r.replace("memcpy(&dwUseHudColors[0], &dwHudColors[0], sizeof(uint32_t)*NUM_RADAR_COLORS);",
              "memcpy(&dwUseHudColors[0], &dwHudColors[0], sizeof(uint32_t)*NUM_RADAR_COLORS);\n\tdwUseHudColors[0] = 0xFF0000FF;\n\tdwUseHudColors[11] = 0xFF0000FF;\n\tdwUseHudColors[12] = 0xFF0000FF;", 1)
open(p5, "w", encoding="utf-8").write(r)

# 5. Render server TextDraws (food/hunger, speedometer, logos, etc.) in Render2dStuff_hook
#    AND uncomment ScrShowTextDraw in scriptrpc.cpp (which was commented out upstream)
p6 = "app/src/main/cpp/samp/game/hooks.cpp"
h = open(p6, encoding="utf-8", errors="ignore").read()
td_old = """        CTextDrawPool* pTextDrawPool = pNetGame->GetTextDrawPool();
        if (pTextDrawPool) {
            if (pTextDrawPool->GetState() == false) {
                pTextDrawPool->SnapshotProcess();
            }
            pTextDrawPool->Draw();
        }"""
# hooks.cpp in upstream has the original unpatched block:
td_upstream = """        CTextDrawPool* pTextDrawPool = pNetGame->GetTextDrawPool();
        if (pTextDrawPool && pTextDrawPool->GetState() == false) {
            pTextDrawPool->SnapshotProcess();
        }"""
td_new = """        CTextDrawPool* pTextDrawPool = pNetGame->GetTextDrawPool();
        if (pTextDrawPool) {
            pTextDrawPool->Draw();
        }"""
assert td_upstream in h, "Target TextDraw block not found in hooks.cpp"
h = h.replace(td_upstream, td_new, 1)
# Fix 64-bit pointer truncation in _RwTextureDestroy_hook (int a1 truncated 64-bit RwTexture* on arm64!)
rtd_old = """int (*_RwTextureDestroy)(int a1);
int _RwTextureDestroy_hook(int a1)
{
    int result; // r0

    if ( (unsigned int)(a1 + 1) >= 2 )
        result = _RwTextureDestroy(a1);
    else
        result = 0;
    return result;
}"""
rtd_new = """int (*_RwTextureDestroy)(uintptr_t a1);
int _RwTextureDestroy_hook(uintptr_t a1)
{
    if (a1 && a1 != (uintptr_t)-1)
        return _RwTextureDestroy(a1);
    return 0;
}"""
h_norm = h.replace("\r\n", "\n")
assert rtd_old in h_norm, "_RwTextureDestroy_hook not found in hooks.cpp"
h = h_norm.replace(rtd_old, rtd_new, 1)
open(p6, "w", encoding="utf-8").write(h)

# Fix uninitialized RwTexture* tex in LoadFromTxdSlot (textdraw.cpp),
# fix DOUBLE-FREE + shared texdb RwTextureDestroy in ~CTextDraw() / SetText() / DestroyTextDrawTexture(),
# and guard Draw()/DrawTextured()/DrawDefault() against invalid slot (-1) or dwStyle > 3 (model preview dwStyle == 5)
p7 = "app/src/main/cpp/samp/game/textdraw.cpp"
td_cpp = open(p7, encoding="utf-8", errors="ignore").read().replace("\r\n", "\n")
assert "RwTexture* tex;" in td_cpp, "RwTexture* tex; not found in textdraw.cpp"
td_cpp = td_cpp.replace("RwTexture* tex;", "RwTexture* tex = nullptr;", 1)
td_dtor_old = """CTextDraw::~CTextDraw()
{
    if (m_TextDrawData.iTextureSlot != -1 && m_TextDrawData.iTextureSlot != 0x0 && TextDrawTexture[m_TextDrawData.iTextureSlot]) RwTextureDestroy((RwTexture*)TextDrawTexture[m_TextDrawData.iTextureSlot]);
    DestroyTextDrawTexture(m_TextDrawData.iTextureSlot);
}"""
td_dtor_new = """CTextDraw::~CTextDraw()
{
    DestroyTextDrawTexture(m_TextDrawData.iTextureSlot);
    m_TextDrawData.iTextureSlot = -1;
}"""
assert td_dtor_old in td_cpp, "CTextDraw::~CTextDraw not found"
td_cpp = td_cpp.replace(td_dtor_old, td_dtor_new, 1)
td_settext_old = """    if (m_TextDrawData.dwStyle == 4 && m_TextDrawData.iTextureSlot != -1)
    {
        DestroyTextDrawTexture(m_TextDrawData.iTextureSlot);
        LoadTexture();
    }"""
td_settext_new = """    if (m_TextDrawData.dwStyle == 4 && m_TextDrawData.iTextureSlot >= 0 && m_TextDrawData.iTextureSlot < 200)
    {
        TextDrawTexture[m_TextDrawData.iTextureSlot] = 0;
        LoadTexture();
    }"""
assert td_settext_old in td_cpp, "CTextDraw::SetText texture reload block not found"
td_cpp = td_cpp.replace(td_settext_old, td_settext_new, 1)
assert "void CTextDraw::Draw()\n{" in td_cpp, "CTextDraw::Draw not found"
td_cpp = td_cpp.replace(
    "void CTextDraw::Draw()\n{",
    "void CTextDraw::Draw()\n{\n    if (m_TextDrawData.dwStyle == 5) return;\n    if (m_TextDrawData.dwStyle == 4 && (m_TextDrawData.iTextureSlot < 0 || m_TextDrawData.iTextureSlot >= 200)) return;",
    1,
)
assert "void CTextDraw::DrawDefault()\n{" in td_cpp, "CTextDraw::DrawDefault not found"
td_cpp = td_cpp.replace(
    "void CTextDraw::DrawDefault()\n{",
    "void CTextDraw::DrawDefault()\n{\n    if (m_TextDrawData.dwStyle > 3) return;",
    1,
)
assert "void CTextDraw::DrawTextured()\n{" in td_cpp, "CTextDraw::DrawTextured not found"
td_cpp = td_cpp.replace(
    "void CTextDraw::DrawTextured()\n{",
    "void CTextDraw::DrawTextured()\n{\n    if (m_TextDrawData.iTextureSlot < 0 || m_TextDrawData.iTextureSlot >= 200) return;",
    1,
)
# Skip non-sprite strings containing multiple colons (e.g. broken clock "1974919912:14:51" spamming 30 disk flushes/sec!)
assert "    char* szTexture = strchr(m_szText, ':');\n    if (szTexture == nullptr) return;" in td_cpp, "CTextDraw::LoadTexture strchr not found"
td_cpp = td_cpp.replace(
    "    char* szTexture = strchr(m_szText, ':');\n    if (szTexture == nullptr) return;",
    "    char* szTexture = strchr(m_szText, ':');\n    if (szTexture == nullptr) return;\n    if (strchr(szTexture + 1, ':') != nullptr) return;",
    1,
)
open(p7, "w", encoding="utf-8").write(td_cpp)

# Never call RwTextureDestroy on shared texdb textures in DestroyTextDrawTexture (prevents Scudo heap corruption!)
p7b = "app/src/main/cpp/samp/game/util.cpp"
u_cpp = open(p7b, encoding="utf-8", errors="ignore").read().replace("\r\n", "\n")
dtt_old = """void DestroyTextDrawTexture(int index)
{
\tuintptr_t pTexture;

\tif (index >= 0 && index < 200)
\t{
\t\tpTexture = TextDrawTexture[index];
\t\tbTextDrawTextureSlotState[index] = false;
\t\tif (pTexture)
\t\t\tRwTextureDestroy(reinterpret_cast<RwTexture *>(pTexture));

\t\tTextDrawTexture[index] = 0;
\t}
}"""
dtt_new = """void DestroyTextDrawTexture(int index)
{
\tif (index >= 0 && index < 200)
\t{
\t\tbTextDrawTextureSlotState[index] = false;
\t\tTextDrawTexture[index] = 0;
\t}
}"""
assert dtt_old in u_cpp, "DestroyTextDrawTexture not found in util.cpp"
u_cpp = u_cpp.replace(dtt_old, dtt_new, 1)
open(p7b, "w", encoding="utf-8").write(u_cpp)

# Bounds-check CTextDrawPool::New and Delete against wTextDrawID >= MAX_TEXT_DRAWS (e.g. INVALID_TEXT_DRAW 65535)
p7c = "app/src/main/cpp/samp/net/textdrawpool.cpp"
tdp_cpp = open(p7c, encoding="utf-8", errors="ignore").read().replace("\r\n", "\n")
assert "void CTextDrawPool::New(uint16_t wTextDrawID, TEXT_DRAW_TRANSMIT* pTextDrawTransmit, const char* szText)\n{" in tdp_cpp, "CTextDrawPool::New not found"
tdp_cpp = tdp_cpp.replace(
    "void CTextDrawPool::New(uint16_t wTextDrawID, TEXT_DRAW_TRANSMIT* pTextDrawTransmit, const char* szText)\n{",
    "void CTextDrawPool::New(uint16_t wTextDrawID, TEXT_DRAW_TRANSMIT* pTextDrawTransmit, const char* szText)\n{\n    if (wTextDrawID >= MAX_TEXT_DRAWS) return;",
    1,
)
assert "void CTextDrawPool::Delete(uint16_t wTextDrawID)\n{" in tdp_cpp, "CTextDrawPool::Delete not found"
tdp_cpp = tdp_cpp.replace(
    "void CTextDrawPool::Delete(uint16_t wTextDrawID)\n{",
    "void CTextDrawPool::Delete(uint16_t wTextDrawID)\n{\n    if (wTextDrawID >= MAX_TEXT_DRAWS) return;",
    1,
)
open(p7c, "w", encoding="utf-8").write(tdp_cpp)

# Fix wrong CFont::SetWrapX offset in font.cpp (0x6CF0B0 jumped into CPlane::PreRender -> FxSystem_c::AddParticle crash!)
# Real _ZN5CFont8SetWrapxEf in GTA 2.11 libGame.so is 0x5D8108
# Also fix CRITICAL Scudo heap buffer overflow + new[]/delete mismatch in CFont::PrintString:
# upstream allocated new uint16_t[0xFF] (510 bytes, Scudo class 0x0e / 576B payload) and called unbounded AsciiToGxtChar + delete,
# so any TextDraw > 255 chars (such as every 308-405 char Tutorial slide -> 618-812 bytes!) smashed the next Scudo chunk header!
p8 = "app/src/main/cpp/samp/game/font.cpp"
f_cpp = open(p8, encoding="utf-8", errors="ignore").read().replace("\r\n", "\n")
assert "0x6CF0B0" in f_cpp, "0x6CF0B0 not found in font.cpp"
f_cpp = f_cpp.replace("0x6CF0B0", "0x5D8108", 1)
ps_old = """void CFont::PrintString(float posX, float posY, const char* string)
{
\tuint16_t* gxt_string = new uint16_t[0xFF];
\tCFont::AsciiToGxtChar(string, gxt_string);
\t((void (*)(float, float, uint16_t*))(g_libGTASA + 0x5D6EC4))(posX, posY, gxt_string);
\tdelete gxt_string;
\t((void (*)())(g_libGTASA + 0x5D6090))();//53411C ; _DWORD CFont::RenderFontBuffer(CFont *__hidden this)
}"""
ps_new = """void CFont::PrintString(float posX, float posY, const char* string)
{
\tif (!string || !string[0]) return;
\tuint16_t gxt_string[1024];
\tsize_t i = 0;
\tfor (; i < 1023 && string[i] != '\\0'; ++i)
\t\tgxt_string[i] = static_cast<uint8_t>(string[i]);
\tgxt_string[i] = 0;
\t((void (*)(float, float, uint16_t*))(g_libGTASA + 0x5D6EC4))(posX, posY, gxt_string);
\t((void (*)())(g_libGTASA + 0x5D6090))();
}"""
assert ps_old in f_cpp, "CFont::PrintString block not found in font.cpp"
f_cpp = f_cpp.replace(ps_old, ps_new, 1)
open(p8, "w", encoding="utf-8").write(f_cpp)

# Fix malloc()/delete Scudo allocator mismatch and add bounds checks in net/gangzonepool.cpp
p8b = "app/src/main/cpp/samp/net/gangzonepool.cpp"
gz_cpp = open(p8b, encoding="utf-8", errors="ignore").read().replace("\r\n", "\n")
assert "GANG_ZONE *pGangZone = (GANG_ZONE*)malloc(sizeof(GANG_ZONE));" in gz_cpp, "gangzone malloc not found"
gz_cpp = gz_cpp.replace(
    "GANG_ZONE *pGangZone = (GANG_ZONE*)malloc(sizeof(GANG_ZONE));",
    "GANG_ZONE *pGangZone = new GANG_ZONE();",
    1,
)
gz_cpp = gz_cpp.replace(
    "void CGangZonePool::New(uint16_t wZoneID, float fMinX, float fMinY, float fMaxX, float fMaxY, uint32_t dwColor)\n{",
    "void CGangZonePool::New(uint16_t wZoneID, float fMinX, float fMinY, float fMaxX, float fMaxY, uint32_t dwColor)\n{\n    if (wZoneID >= MAX_GANG_ZONES) return;",
    1,
)
gz_cpp = gz_cpp.replace(
    "void CGangZonePool::Delete(uint16_t wZoneID)\n{",
    "void CGangZonePool::Delete(uint16_t wZoneID)\n{\n    if (wZoneID >= MAX_GANG_ZONES) return;",
    1,
)
open(p8b, "w", encoding="utf-8").write(gz_cpp)

# Uncomment ScrShowTextDraw in scriptrpc.cpp
s_td = open(p, encoding="utf-8", errors="ignore").read()
old_show_td = """void ScrShowTextDraw(RPCParameters* rpcParams)
{
    /*"""
old_show_td_end = """\tpTextDrawPool->New(wTextDrawID, &textDrawTransmit, szText);
     */
}"""
assert old_show_td in s_td and old_show_td_end in s_td, "ScrShowTextDraw comment block not found in scriptrpc.cpp"
s_td = s_td.replace(old_show_td, "void ScrShowTextDraw(RPCParameters* rpcParams)\n{", 1)
s_td = s_td.replace(
    old_show_td_end,
    "\tif (wTextLength < 1024 && wTextDrawID < MAX_TEXT_DRAWS) pTextDrawPool->New(wTextDrawID, &textDrawTransmit, szText);\n}",
    1,
)
open(p, "w", encoding="utf-8").write(s_td)

# Fix TogglePlayerControllable getting stuck frozen (events, races, driving test):
# Never skip TogglePlayerControllable(1), log exact value, and explicitly clear CPad::DisablePlayerControls (offset 0x110)
p9 = "app/src/main/cpp/samp/game/playerped.cpp"
ped_cpp = open(p9, encoding="utf-8", errors="ignore").read()
tpc_old = """    if(!bControllable)
    {
        Log("TogglePlayerControllable5");
        ScriptCommand(&toggle_player_controllable, m_bytePlayerNumber, 0);
        ScriptCommand(&lock_actor, m_dwGTAId, 1);
    }
    else if(bControllable)
    {
        Log("TogglePlayerControllable6");
        ScriptCommand(&toggle_player_controllable, m_bytePlayerNumber, 1);
        ScriptCommand(&lock_actor, m_dwGTAId, 0);
    }"""
tpc_new = """    Log("TogglePlayerControllable(%d)", bControllable ? 1 : 0);
    if(!bControllable)
    {
        Log("TogglePlayerControllable5");
        ScriptCommand(&toggle_player_controllable, m_bytePlayerNumber, 0);
        ScriptCommand(&lock_actor, m_dwGTAId, 1);
    }
    else if(bControllable)
    {
        Log("TogglePlayerControllable6");
        ScriptCommand(&toggle_player_controllable, m_bytePlayerNumber, 1);
        ScriptCommand(&lock_actor, m_dwGTAId, 0);
        if (m_bytePlayerNumber == 0) {
            uintptr_t pPad = ((uintptr_t(*)(int))(g_libGTASA + 0x49B8FC))(0);
            if (pPad) {
                ((void(*)(uintptr_t, bool, bool))(g_libGTASA + 0x49AC18))(pPad, true, false);
                *(uint16_t*)(pPad + 0x110) = 0;
            }
        }
    }"""
assert tpc_old in ped_cpp, "TogglePlayerControllable block not found in playerped.cpp"
ped_cpp = ped_cpp.replace(tpc_old, tpc_new, 1)
open(p9, "w", encoding="utf-8").write(ped_cpp)

# Fix 64-bit ScriptCommand 'v' ref write overflow (arm64-v8a):
# GTA SA script vars (CRunningScript::m_Refs[42]) are 32-bit (int32), but Refs[] was uintptr* (8 bytes on arm64).
# RetrieveRefs() executed 8-byte `str x11, [x12]` into 4-byte uint32_t variables such as
# CGame::m_dwRaceCheckpointHandle (offset 292), overwriting CGame::m_bInputEnable (offset 296) with 0x00!
# That disabled ALL GTA touch controls + Pause on every race/event/driving-test checkpoint while ImGui chat still worked.
p10 = "app/src/main/cpp/samp/game/scripting.h"
scr_h = open(p10, encoding="utf-8", errors="ignore").read()
assert "static inline uintptr           *Refs[GAME_SCRIPT_MAX_REFS];" in scr_h, "Refs[] decl not found in scripting.h"
scr_h = scr_h.replace(
    "static inline uintptr           *Refs[GAME_SCRIPT_MAX_REFS];",
    "static inline void              *Refs[GAME_SCRIPT_MAX_REFS];",
    1,
)
assert "void AddRefParam(uintptr *ref)" in scr_h, "AddRefParam not found in scripting.h"
scr_h = scr_h.replace(
    "void AddRefParam(uintptr *ref) {\n        IP.Write(PARAMETER_REF);\n\n        Refs[ref_pos] = ref;\n        m_Refs[ref_pos] = *ref;",
    "void AddRefParam(void *ref) {\n        IP.Write(PARAMETER_REF);\n\n        Refs[ref_pos] = ref;\n        int32_t tmp = 0;\n        if (ref) memcpy(&tmp, ref, sizeof(int32_t));\n        m_Refs[ref_pos] = tmp;",
    1,
)
assert "*Refs[i] = m_Refs[i];" in scr_h, "RetrieveRefs store not found in scripting.h"
scr_h = scr_h.replace(
    "*Refs[i] = m_Refs[i];",
    "if (Refs[i]) memcpy(Refs[i], &m_Refs[i], sizeof(int32_t));",
    1,
)
open(p10, "w", encoding="utf-8").write(scr_h)

p11 = "app/src/main/cpp/samp/game/scripting.cpp"
scr_cpp = open(p11, encoding="utf-8", errors="ignore").read()
assert "uintptr *v = va_arg(ap, uintptr*);" in scr_cpp, "va_arg uintptr* not found in scripting.cpp"
scr_cpp = scr_cpp.replace(
    "uintptr *v = va_arg(ap, uintptr*);",
    "void *v = va_arg(ap, void*);",
    1,
)
open(p11, "w", encoding="utf-8").write(scr_cpp)

# Ensure uintptr variables written via 32-bit 'v' ref have upper 32 bits zeroed beforehand
p12 = "app/src/main/cpp/samp/game/actor.cpp"
act_cpp = open(p12, encoding="utf-8", errors="ignore").read()
assert "ScriptCommand(&create_actor, 5, iSkin, fX, fY, fZ, &m_dwGTAId);" in act_cpp, "create_actor not found in actor.cpp"
act_cpp = act_cpp.replace(
    "ScriptCommand(&create_actor, 5, iSkin, fX, fY, fZ, &m_dwGTAId);",
    "m_dwGTAId = 0;\n    ScriptCommand(&create_actor, 5, iSkin, fX, fY, fZ, &m_dwGTAId);",
    1,
)
open(p12, "w", encoding="utf-8").write(act_cpp)

p13 = "app/src/main/cpp/samp/game/game.cpp"
gm_cpp = open(p13, encoding="utf-8", errors="ignore").read()
assert "uintptr hnd;" in gm_cpp, "uintptr hnd not found in game.cpp"
gm_cpp = gm_cpp.replace("uintptr hnd;", "uintptr hnd = 0;", 1)
open(p13, "w", encoding="utf-8").write(gm_cpp)

# Fix Portuguese accents (Windows-1252 instead of Russian Windows-1251), fix 1-byte heap overflow in utf2cp, and translate Russian dialog input strings
p14 = "app/src/main/cpp/samp/vendor/encoding/encoding.cpp"
enc_cpp = open(p14, encoding="utf-8", errors="ignore").read().replace("\r\n", "\n")
utf2cp_old = """    char* output = new char[len];
    convert_utf8_to_windows1251(buff, output, len);
    std::string ns(output);
    return ns;"""
utf2cp_new = """    char* output = new char[len + 1];
    output[0] = 0;
    convert_utf8_to_windows1251(buff, output, len);
    std::string ns(output);
    delete[] output;
    return ns;"""
assert utf2cp_old in enc_cpp, "utf2cp block not found in encoding.cpp"
enc_cpp = enc_cpp.replace(utf2cp_old, utf2cp_new, 1)
tbl_start = enc_cpp.find("static const int table[128] = {")
tbl_end = enc_cpp.find("};", tbl_start)
assert tbl_start != -1 and tbl_end != -1, "table[128] not found in encoding.cpp"
cp1252_vals = []
for b in range(0x80, 0x100):
    try:
        u8 = bytes([b]).decode("cp1252").encode("utf-8")
        v = 0
        for k, ub in enumerate(u8):
            v |= ub << (8 * k)
    except UnicodeDecodeError:
        v = 0
    cp1252_vals.append(f"0x{v:X}" if v else "0")
rows = ["            " + ", ".join(cp1252_vals[i:i+8]) for i in range(0, 128, 8)]
new_tbl = "static const int table[128] = {\n" + ",\n".join(rows) + "\n    "
enc_cpp = enc_cpp[:tbl_start] + new_tbl + enc_cpp[tbl_end:]
open(p14, "w", encoding="utf-8").write(enc_cpp)

p15 = "app/src/main/java/com/gta/game/ui/dialog/DialogManager.java"
dm_java = open(p15, encoding="utf-8", errors="ignore").read()
assert '"windows-1251"' in dm_java, '"windows-1251" not found in DialogManager.java'
dm_java = dm_java.replace('"windows-1251"', '"windows-1252"')
open(p15, "w", encoding="utf-8").write(dm_java)

p16 = "app/src/main/res/layout/dialog.xml"
dlg_xml = open(p16, encoding="utf-8", errors="ignore").read()
for ru, pt in [
    ("Нажмите для ввода", "Toque para digitar"),
    ("Войти", "Entrar"),
    ("Отмена", "Cancelar"),
]:
    dlg_xml = dlg_xml.replace(ru, pt)
open(p16, "w", encoding="utf-8").write(dlg_xml)

# Set GTA SA Mobile launcher icon (@mipmap/ic_launcher), allow portrait+landscape on MainActivity, and remove overriding anydpi-v26 XML & old webp icons
p17 = "app/src/main/AndroidManifest.xml"
if os.path.exists(p17):
    mf = open(p17, encoding="utf-8", errors="ignore").read()
    mf = mf.replace('android:icon="@drawable/ic_launcher_background"', 'android:icon="@mipmap/ic_launcher"')
    if 'android:roundIcon=' not in mf and 'android:icon="@mipmap/ic_launcher"' in mf:
        mf = mf.replace('android:icon="@mipmap/ic_launcher"', 'android:icon="@mipmap/ic_launcher"\n        android:roundIcon="@mipmap/ic_launcher_round"', 1)
    def _orient_main(m):
        tag = m.group(0)
        if "MainActivity" in tag:
            return re.sub(r'android:screenOrientation="[^"]*"', 'android:screenOrientation="sensor"', tag)
        return tag
    mf = re.sub(r'<activity\b[^>]*>', _orient_main, mf, flags=re.DOTALL)
    open(p17, "w", encoding="utf-8").write(mf)
for old_ic in [
    "app/src/main/res/mipmap-anydpi-v26/ic_launcher.xml",
    "app/src/main/res/mipmap-anydpi-v26/ic_launcher_round.xml",
    "app/src/main/res/mipmap-mdpi/ic_launcher.webp",
    "app/src/main/res/mipmap-mdpi/ic_launcher_round.webp",
    "app/src/main/res/mipmap-hdpi/ic_launcher.webp",
    "app/src/main/res/mipmap-hdpi/ic_launcher_round.webp",
    "app/src/main/res/mipmap-xhdpi/ic_launcher.webp",
    "app/src/main/res/mipmap-xhdpi/ic_launcher_round.webp",
    "app/src/main/res/mipmap-xxhdpi/ic_launcher.webp",
    "app/src/main/res/mipmap-xxhdpi/ic_launcher_round.webp",
    "app/src/main/res/mipmap-xxxhdpi/ic_launcher.webp",
    "app/src/main/res/mipmap-xxxhdpi/ic_launcher_round.webp",
]:
    if os.path.exists(old_ic):
        os.remove(old_ic)

# Enable full SampVoice VoIP client (safe when server has no SampVoice; activates automatically on VoIP hosts!)
# 1. Uncomment CVoiceRender callbacks in imguiwrapper.cpp (fixing Render:: -> CVoiceRender::)
p18 = "app/src/main/cpp/samp/gui/imguiwrapper.cpp"
iw = open(p18, encoding="utf-8", errors="ignore").read().replace("\r\n", "\n")
iw_init_old = """    /*for (const auto& deviceInitCallback : Render::deviceInitCallbacks) {
        if (deviceInitCallback != nullptr) {
            deviceInitCallback();
        }
    }*/"""
iw_init_new = """    for (const auto& deviceInitCallback : CVoiceRender::deviceInitCallbacks) {
        if (deviceInitCallback != nullptr) {
            deviceInitCallback();
        }
    }"""
assert iw_init_old in iw, "deviceInitCallbacks comment block not found in imguiwrapper.cpp"
iw = iw.replace(iw_init_old, iw_init_new, 1)

iw_rend_old = """\t/*if (pNetGame) {

\t\tif (pUI->dialog()->visible() || pUI->playertablist()->visible() || pNetGame->GetTextDrawPool()->GetState()) {
\t\t\tSpeakerList::Hide();
\t\t\tMicroIcon::Hide();
\t\t}
\t\telse if (MicroIcon::hasShowed) {
\t\t\tSpeakerList::Show();
\t\t\tMicroIcon::Show();
\t\t}

\t\tfor (const auto& renderCallback : Render::renderCallbacks) {
\t\t\tif (renderCallback != nullptr) {
\t\t\t\trenderCallback();
\t\t\t}
\t\t}
\t}*/"""
iw_rend_new = """\tif (pNetGame) {
\t\tif ((pUI && (pUI->dialog()->visible() || pUI->playertablist()->visible())) || (pNetGame->GetTextDrawPool() && pNetGame->GetTextDrawPool()->GetState())) {
\t\t\tSpeakerList::Hide();
\t\t\tMicroIcon::Hide();
\t\t}
\t\telse if (MicroIcon::hasShowed) {
\t\t\tSpeakerList::Show();
\t\t\tMicroIcon::Show();
\t\t}

\t\tfor (const auto& renderCallback : CVoiceRender::renderCallbacks) {
\t\t\tif (renderCallback != nullptr) {
\t\t\t\trenderCallback();
\t\t\t}
\t\t}
\t}"""
assert iw_rend_old in iw, "renderCallbacks comment block not found in imguiwrapper.cpp"
iw = iw.replace(iw_rend_old, iw_rend_new, 1)

iw_free_old = """\t/*for (const auto& deviceFreeCallback : Render::deviceFreeCallbacks) {
\t\tif (deviceFreeCallback != nullptr) {
\t\t\tdeviceFreeCallback();
\t\t}
\t}*/"""
iw_free_new = """\tfor (const auto& deviceFreeCallback : CVoiceRender::deviceFreeCallbacks) {
\t\tif (deviceFreeCallback != nullptr) {
\t\t\tdeviceFreeCallback();
\t\t}
\t}"""
assert iw_free_old in iw, "deviceFreeCallbacks comment block not found in imguiwrapper.cpp"
iw = iw.replace(iw_free_old, iw_free_new, 1)
assert "\t\t\tdelete m_vertexBuffer;" in iw, "delete m_vertexBuffer not found in imguiwrapper.cpp"
iw = iw.replace("\t\t\tdelete m_vertexBuffer;", "\t\t\tdelete[] m_vertexBuffer;", 1)
open(p18, "w", encoding="utf-8").write(iw)

# 2. Mark Samp::loadStatus = true on Samp::Init() so Plugin::MainLoop() runs
p19 = "app/src/main/cpp/samp/voice/include/util/Samp.cpp"
sc = open(p19, encoding="utf-8", errors="ignore").read().replace("\r\n", "\n")
assert "    Samp::loadStatus = false;\n\n    LogVoice(\"[dbg:samp:init] : module initialized\");" in sc, "Samp::Init loadStatus not found"
sc = sc.replace(
    "    Samp::loadStatus = false;\n\n    LogVoice(\"[dbg:samp:init] : module initialized\");",
    "    Samp::loadStatus = true;\n\n    LogVoice(\"[dbg:samp:init] : module initialized\");",
    1,
)
open(p19, "w", encoding="utf-8").write(sc)

# 3. Network.h / Network.cpp: add Network::IsConnected(), set SO_RCVTIMEO (500ms) so keepalives fire during silence
p20 = "app/src/main/cpp/samp/voice/Network.h"
nh = open(p20, encoding="utf-8", errors="ignore").read().replace("\r\n", "\n")
assert "    static void Free() noexcept;" in nh, "Network::Free decl not found"
nh = nh.replace(
    "    static void Free() noexcept;",
    "    static void Free() noexcept;\n    static bool IsConnected() noexcept;",
    1,
)
open(p20, "w", encoding="utf-8").write(nh)

p21 = "app/src/main/cpp/samp/voice/Network.cpp"
nc = open(p21, encoding="utf-8", errors="ignore").read().replace("\r\n", "\n")
if "#include <cerrno>" not in nc:
    nc = "#include <cerrno>\n#include <sys/time.h>\n" + nc
assert "    Network::initStatus = true;\n\n    return true;\n}" in nc, "Network::Init tail not found"
nc = nc.replace(
    "    Network::initStatus = true;\n\n    return true;\n}",
    "    struct timeval tv { 0, 500000 };\n    setsockopt(Network::socketHandle, SOL_SOCKET, SO_RCVTIMEO, &tv, sizeof(tv));\n\n    Network::initStatus = true;\n\n    return true;\n}\n\nbool Network::IsConnected() noexcept\n{\n    return Network::initStatus && Network::connectionStatus == ConnectionStatus::Connected;\n}",
    1,
)
assert "        if(received == SOCKET_ERROR)\n            break;" in nc, "VoiceThread SOCKET_ERROR check not found"
nc = nc.replace(
    "        if(received == SOCKET_ERROR)\n            break;",
    "        if(received == SOCKET_ERROR) {\n            if (errno == EAGAIN || errno == EWOULDBLOCK || errno == EINTR) continue;\n            break;\n        }",
    1,
)
open(p21, "w", encoding="utf-8").write(nc)

# 4. MicroIcon.cpp: load micro_passive / micro_active / micro_muted properly
p22 = "app/src/main/cpp/samp/voice/MicroIcon.cpp"
mi = open(p22, encoding="utf-8", errors="ignore").read().replace("\r\n", "\n")
mi_old = """        MicroIcon::tPassiveIcon = (RwTexture*)CUtil::LoadTextureFromDB("samp", "micro_muted");
        //if (Server != 40) MicroIcon::tActiveIcon = (RwTexture*)CUtil::LoadTextureFromDB("samp", "voice_on");
        //if (Server == 40) MicroIcon::tActiveIcon = (RwTexture*)CUtil::LoadTextureFromDB("samp", "mic3");
        MicroIcon::tMutedIcon = (RwTexture*)CUtil::LoadTextureFromDB("samp", "micro_muted");//micro_muted"""
mi_new = """        MicroIcon::tPassiveIcon = (RwTexture*)CUtil::LoadTextureFromDB("samp", "micro_passive");
        MicroIcon::tActiveIcon = (RwTexture*)CUtil::LoadTextureFromDB("samp", "micro_active");
        MicroIcon::tMutedIcon = (RwTexture*)CUtil::LoadTextureFromDB("samp", "micro_muted");"""
assert mi_old in mi, "MicroIcon icon block not found"
mi = mi.replace(mi_old, mi_new, 1)
open(p22, "w", encoding="utf-8").write(mi)

# 5. SpeakerList.cpp: initialize curTextLine = 0 and null-guard tSpeakerIcon->raster
p23 = "app/src/main/cpp/samp/voice/SpeakerList.cpp"
sl = open(p23, encoding="utf-8", errors="ignore").read().replace("\r\n", "\n")
assert "    int curTextLine;" in sl, "curTextLine not found in SpeakerList.cpp"
sl = sl.replace("    int curTextLine;", "    int curTextLine = 0;", 1)
sl = sl.replace(
    "ImGui::GetBackgroundDrawList()->AddImage((ImTextureID)SpeakerList::tSpeakerIcon->raster, a, b);",
    "if (SpeakerList::tSpeakerIcon && SpeakerList::tSpeakerIcon->raster) ImGui::GetBackgroundDrawList()->AddImage((ImTextureID)SpeakerList::tSpeakerIcon->raster, a, b);",
)
open(p23, "w", encoding="utf-8").write(sl)

# 6. Plugin.cpp: null-guard player->m_pPed and only update 3D audio / SpeakerList when voice is connected
p24 = "app/src/main/cpp/samp/voice/Plugin.cpp"
pl = open(p24, encoding="utf-8", errors="ignore").read().replace("\r\n", "\n")
pl_old = """    // Update listener position for 3D audio and apply changes
    if (pGame && pGame->FindPlayerPed()) {
        CPlayerPed* player = pGame->FindPlayerPed();
        const BASS_3DVECTOR* pos = reinterpret_cast<const BASS_3DVECTOR*>(&player->m_pPed->GetPosition());
        // Leave velocity/front/top as previously set/default for simplicity
        BASS_Set3DPosition(pos, nullptr, nullptr, nullptr);
    }
    BASS_Apply3D();
    SpeakerList::Render();"""
pl_new = """    if (Network::IsConnected()) {
        if (pGame && pGame->FindPlayerPed() && pGame->FindPlayerPed()->m_pPed) {
            CPlayerPed* player = pGame->FindPlayerPed();
            const BASS_3DVECTOR* pos = reinterpret_cast<const BASS_3DVECTOR*>(&player->m_pPed->GetPosition());
            BASS_Set3DPosition(pos, nullptr, nullptr, nullptr);
        }
        BASS_Apply3D();
        SpeakerList::Render();
    }"""
assert pl_old in pl, "Plugin::OnRender 3D audio block not found"
pl = pl.replace(pl_old, pl_new, 1)
open(p24, "w", encoding="utf-8").write(pl)

# 7. voicebutton.h: only show/handle VoiceButton when SampVoice server is connected + null-guard textures
p25 = "app/src/main/cpp/samp/gui/samp_widgets/voicebutton.h"
vb = open(p25, encoding="utf-8", errors="ignore").read().replace("\r\n", "\n")
assert '#include "util/CUtil.h"' in vb, "CUtil.h include not found in voicebutton.h"
vb = vb.replace('#include "util/CUtil.h"', '#include "util/CUtil.h"\n#include "voice/Network.h"', 1)
vb_draw_old = """\t\tif(!pSettings->Get().bVoiceChatEnable) return;

\t\tif (countdown > 0 && recording() == 1) countdown--;
\t\tif (countdown == 0 && recording() == 1) setRecording(0);
\t\trenderer->drawImage(absolutePosition(), absolutePosition() + size(),
\t\t\trecording() ? m_texture_micro_on->raster : m_texture_micro_off->raster);"""
vb_draw_new = """\t\tif(!pSettings->Get().bVoiceChatEnable || !Network::IsConnected()) return;

\t\tif (countdown > 0 && recording() == 1) countdown--;
\t\tif (countdown == 0 && recording() == 1) setRecording(0);
\t\tRwTexture* tex = recording() ? m_texture_micro_on : m_texture_micro_off;
\t\tif(!tex || !tex->raster) return;
\t\trenderer->drawImage(absolutePosition(), absolutePosition() + size(), tex->raster);"""
assert vb_draw_old in vb, "VoiceButton::draw block not found"
vb = vb.replace(vb_draw_old, vb_draw_new, 1)
vb = vb.replace(
    "\tvoid touchPushEvent() override\n\t{",
    "\tvoid touchPushEvent() override\n\t{\n\t\tif(!pSettings->Get().bVoiceChatEnable || !Network::IsConnected()) return;",
    1,
)
open(p25, "w", encoding="utf-8").write(vb)

# 8. ControlPacket.h: fix 64-bit bug (uint8_t* data -> uint8_t data[]; otherwise sizeof(ControlPacket)==12 instead of 4 and every SV packet fails!)
p25b = "app/src/main/cpp/samp/voice/ControlPacket.h"
cp_h = open(p25b, encoding="utf-8", errors="ignore").read().replace("\r\n", "\n")
assert "    uint8_t* data;" in cp_h, "uint8_t* data; not found in ControlPacket.h"
cp_h = cp_h.replace("    uint8_t* data;", "    uint8_t data[];", 1)
open(p25b, "w", encoding="utf-8").write(cp_h)

# 9. settings.cpp: default VoiceChatEnable to true (safe because VoiceButton only shows when Network::IsConnected())
p26 = "app/src/main/cpp/samp/settings.cpp"
st_cpp = open(p26, encoding="utf-8", errors="ignore").read().replace("\r\n", "\n")
assert 'reader.GetBoolean("gui", "VoiceChatEnable", false)' in st_cpp, "VoiceChatEnable default not found in settings.cpp"
st_cpp = st_cpp.replace(
    'reader.GetBoolean("gui", "VoiceChatEnable", false)',
    'reader.GetBoolean("gui", "VoiceChatEnable", true)',
    1,
)
open(p26, "w", encoding="utf-8").write(st_cpp)

# 10. main.cpp: remove uninitialized buffer passed to fopen(buffer, "w") in LogVoice()
p27 = "app/src/main/cpp/samp/main.cpp"
mn_cpp = open(p27, encoding="utf-8", errors="ignore").read().replace("\r\n", "\n")
lv_old = """\tif (flLog == nullptr && pszStorage != nullptr)
\t{
\t\t//sprintf(buffer, "/storage/emulated/0/Android/media/com.gta.game/SAMP/%s", SV::kLogFileName);
\t\tflLog = fopen(buffer, "w");
\t}"""
assert lv_old in mn_cpp, "LogVoice uninit fopen block not found in main.cpp"
mn_cpp = mn_cpp.replace(lv_old, "\t(void)pszStorage;", 1)
open(p27, "w", encoding="utf-8").write(mn_cpp)

# 11. Fix CRITICAL 64-bit CPool slot-size mismatches vs libGame.so (caused SIGSEGV SEGV_ACCERR in CTaskComplex at slot 5143!):
#     - libGame.so _ZN5CTasknwEm uses stride 0xA8 (168B), while upstream CTaskSimpleSlideToCoord was 0x90 (144B) -> 5143*168 > 6000*144!
#     - libGame.so _ZN8CVehiclenwEm / _ZN6CPools10GetVehicleEi uses stride 0xC68 (3176B), while upstream CHeli was 0xC60 (3168B)!
p28 = "app/src/main/cpp/samp/game/Pools.h"
ph = open(p28, encoding="utf-8", errors="ignore").read().replace("\r\n", "\n")
assert "static inline CPool<CTask, CTaskSimpleSlideToCoord>*ms_pTaskPool;" in ph, "ms_pTaskPool decl not found in Pools.h"
ph = ph.replace(
    "class CPools {",
    "class CTaskPoolSlot : public CTaskSimpleSlideToCoord {\n#if !VER_x32\n    uint8_t pad_taskpool[0x18];\n#endif\n};\nVALIDATE_SIZE(CTaskPoolSlot, (VER_x32 ? 0x80 : 0xA8));\n\nclass CPools {",
    1,
)
ph = ph.replace(
    "static inline CPool<CTask, CTaskSimpleSlideToCoord>*ms_pTaskPool;",
    "static inline CPool<CTask, CTaskPoolSlot>*          ms_pTaskPool;",
    1,
)
open(p28, "w", encoding="utf-8").write(ph)

p29 = "app/src/main/cpp/samp/game/Pools.cpp"
pc = open(p29, encoding="utf-8", errors="ignore").read().replace("\r\n", "\n")
assert 'CPools::ms_pTaskPool                = new CPool<CTask, CTaskSimpleSlideToCoord>(6000, "Task");' in pc, "ms_pTaskPool init not found in Pools.cpp"
pc = pc.replace(
    'CPools::ms_pTaskPool                = new CPool<CTask, CTaskSimpleSlideToCoord>(6000, "Task");',
    'CPools::ms_pTaskPool                = new CPool<CTask, CTaskPoolSlot>(6000, "Task");',
    1,
)
open(p29, "w", encoding="utf-8").write(pc)

p30 = "app/src/main/cpp/samp/game/Entity/Heli.h"
hh = open(p30, encoding="utf-8", errors="ignore").read().replace("\r\n", "\n")
assert "uint8_t pad0[0x98];" in hh and "VALIDATE_SIZE(CHeli, (VER_x32 ? 0xA2C : 0xC60));" in hh, "CHeli size block not found in Heli.h"
hh = hh.replace("uint8_t pad0[0x98];", "uint8_t pad0[0xA0];", 1)
hh = hh.replace("VALIDATE_SIZE(CHeli, (VER_x32 ? 0xA2C : 0xC60));", "VALIDATE_SIZE(CHeli, (VER_x32 ? 0xA2C : 0xC68));", 1)
open(p30, "w", encoding="utf-8").write(hh)

# 12. Stop CLocalPlayer::ProcessSpectating() from calling CPed::Teleport() (CWorld::Remove + FlushImmediately + CWorld::Add) 60 times/sec when stationary
p31 = "app/src/main/cpp/samp/net/localplayer.cpp"
lp = open(p31, encoding="utf-8", errors="ignore").read().replace("\r\n", "\n")
lp_old = "\tGetPlayerPed()->m_pPed->SetPosn(spSync.vecPos.x, spSync.vecPos.y, spSync.vecPos.z + 20.0f);"
lp_new = """\tif (GetPlayerPed() && GetPlayerPed()->m_pPed) {
\t\tconst CVector& curPos = GetPlayerPed()->m_pPed->GetPosition();
\t\tfloat dx = curPos.x - spSync.vecPos.x;
\t\tfloat dy = curPos.y - spSync.vecPos.y;
\t\tfloat dz = curPos.z - (spSync.vecPos.z + 20.0f);
\t\tif (dx * dx + dy * dy + dz * dz > 4.0f) {
\t\t\tGetPlayerPed()->m_pPed->SetPosn(spSync.vecPos.x, spSync.vecPos.y, spSync.vecPos.z + 20.0f);
\t\t}
\t}"""
assert lp_old in lp, "ProcessSpectating SetPosn not found in localplayer.cpp"
lp = lp.replace(lp_old, lp_new, 1)
open(p31, "w", encoding="utf-8").write(lp)

print("Patched 64-bit TaskPool (0x90->0xA8), VehiclePool/CHeli (0xC60->0xC68), ProcessSpectating SetPosn throttle, and multi-colon LoadTexture guard")

# 13. Implement RPC_ScrSetShopName (ID 33) + CShopping::LoadShop/RemoveLoadedShop + CShopping::Buy KEY_SPRINT pulse + interior pickup area sync:
#     - Fixes missing red buying marker & cashier inside Pizzeria ("FDPIZA"), Burger Shot ("FDBURG"), Cluckin' Bell ("FDCHICK"), Ammu-Nation, etc.
#     - Ensures buying food on Android sends KEY_SPRINT during camera mode 15 so server hunger (FomeChange) updates identically to PC.
#     - Keeps WIDGET_ENTER_CAR (Cancel/Exit) enabled while a native CMenuSystem shop menu is open inside vehicle-free interiors.
#     - Syncs pickup CObject::m_nAreaCode with CGame::currArea so AddStaticPickup/CreatePickup arrows are always visible inside interiors.
p32_h = "app/src/main/cpp/samp/vendor/raknet/SAMP/SAMPRPC.h"
srpc_h = open(p32_h, encoding="utf-8", errors="ignore").read().replace("\r\n", "\n")
assert "extern int RPC_ScrSetInterior;" in srpc_h, "RPC_ScrSetInterior decl not found in SAMPRPC.h"
if "extern int RPC_ScrSetShopName;" not in srpc_h:
    srpc_h = srpc_h.replace(
        "extern int RPC_ScrSetInterior;",
        "extern int RPC_ScrSetInterior;\nextern int RPC_ScrSetShopName;",
        1,
    )
open(p32_h, "w", encoding="utf-8").write(srpc_h)

p32_c = "app/src/main/cpp/samp/vendor/raknet/SAMP/SAMPRPC.cpp"
srpc_c = open(p32_c, encoding="utf-8", errors="ignore").read().replace("\r\n", "\n")
assert "int RPC_ScrSetInterior = 156;" in srpc_c, "RPC_ScrSetInterior def not found in SAMPRPC.cpp"
if "int RPC_ScrSetShopName =" not in srpc_c:
    srpc_c = srpc_c.replace(
        "int RPC_ScrSetInterior = 156;",
        "int RPC_ScrSetInterior = 156;\nint RPC_ScrSetShopName = 33;",
        1,
    )
open(p32_c, "w", encoding="utf-8").write(srpc_c)

p33 = "app/src/main/cpp/samp/net/scriptrpc.cpp"
sr_shop = open(p33, encoding="utf-8", errors="ignore").read().replace("\r\n", "\n")
assert '#include "textdrawpool.h"' in sr_shop, "textdrawpool.h include not found in scriptrpc.cpp"
assert "\tpGame->FindPlayerPed()->m_pPed->SetInterior(byteInteriorId, true);" in sr_shop, "ScrSetPlayerInterior body not found in scriptrpc.cpp"
assert "\t// RPC_ScrSetShopName" in sr_shop, "// RPC_ScrSetShopName not found in scriptrpc.cpp"

if '../vendor/armhook/patch.h' not in sr_shop:
    sr_shop = sr_shop.replace(
        '#include "textdrawpool.h"',
        '#include "textdrawpool.h"\n#include "../vendor/armhook/patch.h"\n#include <cstddef>',
        1,
    )

shop_helpers = """alignas(8) static char s_szShopEnex[0x40] = {};

static void ClearActiveShop()
{
\tif (pGame && pGame->FindPlayerPed() && pGame->FindPlayerPed()->m_pPed) {
\t\tpGame->FindPlayerPed()->m_pPed->m_pLastEntryExit = nullptr;
\t}
\tif (s_szShopEnex[0] != '\\0') {
\t\tmemset(s_szShopEnex, 0, sizeof(s_szShopEnex));
#if !VER_x32
\t\tCHook::CallFunction<void>(g_libGTASA + 0x44E148); // CShopping::RemoveLoadedShop()
#endif
\t}
}

void ScrSetShopName(RPCParameters* rpcParams)
{
\tstatic_assert(offsetof(CPedGTA, m_pLastEntryExit) == (VER_x32 ? 0x78C : 0x970), "CPedGTA::m_pLastEntryExit offset mismatch");
\tunsigned char* Data = reinterpret_cast<unsigned char*>(rpcParams->input);
\tint iBitLength = rpcParams->numberOfBitsOfData;
\tif (!Data || iBitLength <= 0) return;

\tchar szShopName[33];
\tmemset(szShopName, 0, sizeof(szShopName));
\tRakNet::BitStream bsData(Data, (iBitLength / 8) + 1, false);
\tbsData.Read(szShopName, 32);
\tszShopName[32] = '\\0';

\tfor (int i = 0; szShopName[i]; i++) {
\t\tif (szShopName[i] >= 'a' && szShopName[i] <= 'z') {
\t\t\tszShopName[i] = static_cast<char>(szShopName[i] - 'a' + 'A');
\t\t}
\t}

\tCPlayerPed* pPlayerPed = pGame ? pGame->FindPlayerPed() : nullptr;
\tif (!pPlayerPed || !pPlayerPed->m_pPed) return;

\tif (szShopName[0] == '\\0') {
\t\tClearActiveShop();
\t} else {
\t\tmemset(s_szShopEnex, 0, sizeof(s_szShopEnex));
\t\t// Opcode 0x094B copies m_pLastEntryExit->m_szName into 8-byte short string global s$BA84 (max 7 chars + NUL)
\t\tstrncpy(s_szShopEnex, szShopName, 7);
\t\ts_szShopEnex[7] = '\\0';
\t\tpPlayerPed->m_pPed->m_pLastEntryExit = reinterpret_cast<uintptr_t*>(s_szShopEnex);
#if !VER_x32
\t\tCHook::CallFunction<void>(g_libGTASA + 0x44E994, szShopName); // CShopping::LoadShop(const char*)
#endif
\t}
\tLog("ScrSetShopName: '%s'", szShopName);
}

void ScrSetPlayerInterior(RPCParameters* rpcParams)"""

sr_shop = sr_shop.replace(
    "void ScrSetPlayerInterior(RPCParameters* rpcParams)",
    shop_helpers,
    1,
)
sr_shop = sr_shop.replace(
    "\tpGame->FindPlayerPed()->m_pPed->SetInterior(byteInteriorId, true);",
    "\tpGame->FindPlayerPed()->m_pPed->SetInterior(byteInteriorId, true);\n\tif (byteInteriorId == 0) {\n\t\tClearActiveShop();\n\t}",
    1,
)
sr_shop = sr_shop.replace(
    "\t// RPC_ScrSetShopName",
    "\tpRakClient->RegisterAsRemoteProcedureCall(&RPC_ScrSetShopName, ScrSetShopName);",
    1,
)
sr_shop = sr_shop.replace(
    "\tpRakClient->UnregisterAsRemoteProcedureCall(&RPC_ScrInterpolateCamera);",
    "\tpRakClient->UnregisterAsRemoteProcedureCall(&RPC_ScrInterpolateCamera);\n\tpRakClient->UnregisterAsRemoteProcedureCall(&RPC_ScrSetShopName);",
    1,
)
open(p33, "w", encoding="utf-8").write(sr_shop)

# Hook CShopping::Buy so buying food inside native GTA shops pulses KEY_SPRINT for server-side hunger (FomeChange)
p34 = "app/src/main/cpp/samp/game/hooks.cpp"
hk_shop = open(p34, encoding="utf-8", errors="ignore").read().replace("\r\n", "\n")
assert "void InstallHooks()" in hk_shop, "InstallHooks not found in hooks.cpp"
assert 'CHook::InlineHook("_Z13Render2dStuffv", &Render2dStuff_hook, &Render2dStuff);' in hk_shop, "Render2dStuff hook not found in hooks.cpp"
hk_shop = hk_shop.replace(
    "void InstallHooks()",
    """int g_iShopBuySprintPulse = 0;
void (*CShopping__Buy)(uint32_t itemIndex, int32_t unk);
void CShopping__Buy_hook(uint32_t itemIndex, int32_t unk)
{
    if (CShopping__Buy) CShopping__Buy(itemIndex, unk);
    g_iShopBuySprintPulse = 6;
}

void InstallHooks()""",
    1,
)
hk_shop = hk_shop.replace(
    'CHook::InlineHook("_Z13Render2dStuffv", &Render2dStuff_hook, &Render2dStuff);',
    'CHook::InlineHook("_Z13Render2dStuffv", &Render2dStuff_hook, &Render2dStuff);\n    CHook::InlineHook("_ZN9CShopping3BuyEji", &CShopping__Buy_hook, &CShopping__Buy);',
    1,
)
open(p34, "w", encoding="utf-8").write(hk_shop)

p35 = "app/src/main/cpp/samp/game/playerped.cpp"
pp_shop = open(p35, encoding="utf-8", errors="ignore").read().replace("\r\n", "\n")
gk_old = "    // KEY_SPRINT\n    if(LocalPlayerKeys.bKeys[ePadKeys::KEY_SPRINT]) wRet |= 1;"
gk_new = """    // KEY_SPRINT (+ pulse on native CShopping::Buy so server detects fast-food purchases)
    extern int g_iShopBuySprintPulse;
    if (g_iShopBuySprintPulse > 0) {
        LocalPlayerKeys.bKeys[ePadKeys::KEY_SPRINT] = 1;
        g_iShopBuySprintPulse--;
    }
    if(LocalPlayerKeys.bKeys[ePadKeys::KEY_SPRINT]) wRet |= 1;"""
assert gk_old in pp_shop, "KEY_SPRINT block not found in playerped.cpp"
pp_shop = pp_shop.replace(gk_old, gk_new, 1)
open(p35, "w", encoding="utf-8").write(pp_shop)

# Keep WIDGET_ENTER_CAR enabled when native CMenuSystem shop menu is open (needed to cancel/exit shop menu inside interiors)
p36 = "app/src/main/cpp/samp/game/Widgets/WidgetGta.cpp"
wg_shop = open(p36, encoding="utf-8", errors="ignore").read().replace("\r\n", "\n")
wg_old = "        case WidgetIDs::WIDGET_ENTER_CAR:\n            if (pNetGame) {"
wg_new = """        case WidgetIDs::WIDGET_ENTER_CAR:
#if !VER_x32
            if (*(uint8_t*)(g_libGTASA + 0xA6607B) > 0) { // CMenuSystem::num_menus_in_use
                return STATE_NONE;
            }
#endif
            if (pNetGame) {"""
assert wg_old in wg_shop, "WIDGET_ENTER_CAR block not found in WidgetGta.cpp"
wg_shop = wg_shop.replace(wg_old, wg_new, 1)
open(p36, "w", encoding="utf-8").write(wg_shop)

# Ensure pickup objects always match CGame::currArea so pickups inside interiors (e.g. Pizzeria/24-7) are never hidden
p37 = "app/src/main/cpp/samp/game/Pickups.cpp"
pk_shop = open(p37, encoding="utf-8", errors="ignore").read().replace("\r\n", "\n")
pk_old = """                if (auto& obj = pickup.m_pObject; obj) {
                    CWorld::Add(obj);
                }
            }"""
pk_new = """                if (auto& obj = pickup.m_pObject; obj) {
                    obj->m_nAreaCode = static_cast<eAreaCodes>(CGame::currArea);
                    CWorld::Add(obj);
                }
            }
            if (pickup.m_pObject && pickup.m_pObject->m_nAreaCode != static_cast<eAreaCodes>(CGame::currArea)) {
                pickup.m_pObject->m_nAreaCode = static_cast<eAreaCodes>(CGame::currArea);
            }"""
assert pk_old in pk_shop, "CWorld::Add(obj) block not found in Pickups.cpp"
pk_shop = pk_shop.replace(pk_old, pk_new, 1)
open(p37, "w", encoding="utf-8").write(pk_shop)

print("Patched RPC_ScrSetShopName (ID 33), CShopping::LoadShop/RemoveLoadedShop, CShopping::Buy KEY_SPRINT pulse, WidgetGta shop menu cancel, and interior pickup m_nAreaCode sync")

# 14. Implement Priority 1 + Safe Priority 2 Moz RP features:
#     - Pickups PickedUp(i) trigger (Lixeiro, Camionista, Coveiro, Jornalista, Missoes, Caixinha Surpresa, Hay)
#     - Moving/Positioned/Attached objects (Portoes, Elevador BOPE, Hay, FallOut, ColorMatch, Neons)
#     - Object Material textures + ARGB colors (ColorMatch platforms, map textures) + remove duplicate CObject_Render hook
#     - Weapon Skills (RPC_SetPlayerSkillLevel + WorldPlayerAdd + CPlayerPed::SetSkillLevel)
#     - Chat Bubbles (RPC_ChatBubble + UI::drawList + Scudo buffer safety + continue fix)
#     - Attached Objects on Players (ScrSetPlayerAttachedObject + null-safe AttachObject)
#     - DisableInteriorEnterExits (64-bit CEntryExitManager::mp_poolEntryExits flag clear)
#     - Actor RPCs (ApplyActorAnimation, ClearActorAnimation, SetActorFacingAngle, SetActorPos, SetActorHealth)
#     - Drunk Level (RPC_ScrSetPlayerDrunkLevel)

# 14a. game/Pickup.cpp: null-safe CPickup::Update() + support vehicle pickups (type 14/21)
p38 = "app/src/main/cpp/samp/game/Pickup.cpp"
pku_cpp = open(p38, encoding="utf-8", errors="ignore").read().replace("\r\n", "\n")
pku_old = """bool CPickup::Update() {
    if(!pNetGame || !pNetGame->GetPlayerPool())
        return false;
    auto &ped = pNetGame->GetPlayerPool()->GetLocalPlayer()->GetPlayerPed()->m_pPed;

    auto oldState = m_bIsPicked;

    auto checkPickup = [&]() {
        if (m_nPickupType == PICKUP_2P) {
            if (!ped->IsInVehicle())
                return false;

            if (DistanceBetweenPoints(GetPosn(), ped->pVehicle->GetPosition()) < 1.0f) {
                Remove();
                return true;
            }
            else
                return false;
        }
        else {
            return DistanceBetweenPoints(GetPosn(), ped->GetPosition()) < 0.9f;
        }
    };"""
pku_new = """bool CPickup::Update() {
    if (!pNetGame || !pNetGame->GetPlayerPool())
        return false;
    auto *localPlayer = pNetGame->GetPlayerPool()->GetLocalPlayer();
    if (!localPlayer) return false;
    auto *playerPed = localPlayer->GetPlayerPed();
    if (!playerPed || !playerPed->m_pPed) return false;
    auto *ped = playerPed->m_pPed;

    auto oldState = m_bIsPicked;

    auto checkPickup = [&]() {
        if (m_nPickupType == PICKUP_2P || m_nPickupType == PICKUP_FLOATINGPACKAGE_FLOATING) {
            if (!ped->IsInVehicle() || !ped->pVehicle)
                return false;
            return DistanceBetweenPoints(GetPosn(), ped->pVehicle->GetPosition()) < 2.5f;
        }
        else {
            if (ped->IsInVehicle())
                return false;
            return DistanceBetweenPoints(GetPosn(), ped->GetPosition()) < 1.15f;
        }
    };"""
assert pku_old in pku_cpp, "CPickup::Update block not found in Pickup.cpp"
pku_cpp = pku_cpp.replace(pku_old, pku_new, 1)
open(p38, "w", encoding="utf-8").write(pku_cpp)

# 14b. game/Pickups.cpp: uncomment pPickups->PickedUp(i) so OnPlayerPickUpDynamicPickup fires
p39 = "app/src/main/cpp/samp/game/Pickups.cpp"
pks_cpp = open(p39, encoding="utf-8", errors="ignore").read().replace("\r\n", "\n")
pks_old = """            if (pickup.Update()) {
               // CPickupPool *pPickups = pNetGame->GetPickupPool();
               // pPickups->PickedUp( i );
            }"""
pks_new = """            if (pickup.Update()) {
                if (pNetGame && pNetGame->GetPickupPool()) {
                    pNetGame->GetPickupPool()->PickedUp(i);
                }
            }"""
assert pks_old in pks_cpp, "PickedUp comment block not found in Pickups.cpp"
pks_cpp = pks_cpp.replace(pks_old, pks_new, 1)
open(p39, "w", encoding="utf-8").write(pks_cpp)

# 14c. game/object.cpp: enable CObject::Process (gates/moving/attached objects), harden MoveTo/StopMoving/GetRotation, implement SetAttachedVehicle/AttachToVehicle/SetAttachedObject
p40 = "app/src/main/cpp/samp/game/object.cpp"
obj_cpp = open(p40, encoding="utf-8", errors="ignore").read().replace("\r\n", "\n")
assert "void CObject::Process(float fElapsedTime)\n{/*" in obj_cpp, "CObject::Process comment start not found in object.cpp"
assert "\t}\n */\n}" in obj_cpp, "CObject::Process comment end not found in object.cpp"
obj_cpp = obj_cpp.replace(
    "void CObject::Process(float fElapsedTime)\n{/*",
    """void CObject::Process(float fElapsedTime)
{
\tif (!m_pEntity || !GamePool_Object_GetAt(m_dwGTAId)) return;
\tif (fElapsedTime < 0.0f) fElapsedTime = 0.0f;
\tif (fElapsedTime > 0.25f) fElapsedTime = 0.25f;""",
    1,
)
obj_cpp = obj_cpp.replace("\t}\n */\n}", "\t}\n}", 1)
assert "\t\tdistance = remaining / m_fDistanceToTargetPoint;" in obj_cpp, "m_fDistanceToTargetPoint div not found in object.cpp"
obj_cpp = obj_cpp.replace(
    "\t\tdistance = remaining / m_fDistanceToTargetPoint;",
    "\t\tdistance = (m_fDistanceToTargetPoint > 0.0001f) ? (remaining / m_fDistanceToTargetPoint) : 0.0f;",
    1,
)
assert "    if (!m_pEntity) return;\n\n    m_pEntity->m_matrix->ConvertToEulerAngles(pfX, pfY, pfZ, 21);" in obj_cpp, "GetRotation null check not found in object.cpp"
obj_cpp = obj_cpp.replace(
    "    if (!m_pEntity) return;\n\n    m_pEntity->m_matrix->ConvertToEulerAngles(pfX, pfY, pfZ, 21);",
    "    if (!m_pEntity || !m_pEntity->m_matrix) { *pfX = *pfY = *pfZ = 0.0f; return; }\n\n    m_pEntity->m_matrix->ConvertToEulerAngles(pfX, pfY, pfZ, 21);",
    1,
)
assert "void CObject::MoveTo(float fX, float fY, float fZ, float fSpeed, float fRotX, float fRotY, float fRotZ)\n{\n\tRwMatrix mat;" in obj_cpp, "MoveTo header not found in object.cpp"
obj_cpp = obj_cpp.replace(
    "void CObject::MoveTo(float fX, float fY, float fZ, float fSpeed, float fRotX, float fRotY, float fRotZ)\n{\n\tRwMatrix mat;",
    "void CObject::MoveTo(float fX, float fY, float fZ, float fSpeed, float fRotX, float fRotY, float fRotZ)\n{\n\tif (!m_pEntity || !GamePool_Object_GetAt(m_dwGTAId) || fSpeed <= 0.0f) return;\n\tRwMatrix mat;",
    1,
)
assert "void CObject::StopMoving()\n{\n\tCVector vec = { 0.0f, 0.0f, 0.0f };" in obj_cpp, "StopMoving header not found in object.cpp"
obj_cpp = obj_cpp.replace(
    "void CObject::StopMoving()\n{\n\tCVector vec = { 0.0f, 0.0f, 0.0f };",
    "void CObject::StopMoving()\n{\n\tm_byteMoving &= ~1;\n\tif (!m_pEntity || !GamePool_Object_GetAt(m_dwGTAId)) return;\n\tCVector vec = { 0.0f, 0.0f, 0.0f };",
    1,
)
att_old = """void CObject::SetAttachedObject(uint16_t ObjectID, CVector* vecPos, CVector* vecRot, bool bSyncRotation)
{

}
// 0.3.7
void CObject::SetAttachedVehicle(uint16_t VehicleID, CVector* vecPos, CVector* vecRot)
{

} 
// 0.3.7
void CObject::AttachToVehicle(CVehicle* pVehicle)
{

}"""
att_new = """void CObject::SetAttachedObject(uint16_t ObjectID, CVector* vecPos, CVector* vecRot, bool bSyncRotation)
{
\tm_AttachedObjectID = ObjectID;
\tm_AttachedVehicleID = INVALID_VEHICLE_ID;
\tif (vecPos) m_vecAttachedPos = *vecPos;
\tif (vecRot) m_vecAttachedRot = *vecRot;
\tm_bSyncRotation = bSyncRotation;
}
// 0.3.7
void CObject::SetAttachedVehicle(uint16_t VehicleID, CVector* vecPos, CVector* vecRot)
{
\tm_AttachedVehicleID = VehicleID;
\tm_AttachedObjectID = INVALID_OBJECT_ID;
\tif (vecPos) m_vecAttachedPos = *vecPos;
\tif (vecRot) m_vecAttachedRot = *vecRot;
}
// 0.3.7
void CObject::AttachToVehicle(CVehicle* pVehicle)
{
\tif (!pVehicle || !pVehicle->m_pVehicle || !m_pEntity) return;
\tif (GamePool_Object_GetAt(m_dwGTAId) && GamePool_Vehicle_GetAt(pVehicle->m_dwGTAId)) {
\t\tif (!ScriptCommand(&is_object_attached, m_dwGTAId)) {
\t\t\tScriptCommand(&attach_object_to_car,
\t\t\t              m_dwGTAId,
\t\t\t              pVehicle->m_dwGTAId,
\t\t\t              m_vecAttachedPos.x,
\t\t\t              m_vecAttachedPos.y,
\t\t\t              m_vecAttachedPos.z,
\t\t\t              m_vecAttachedRot.x,
\t\t\t              m_vecAttachedRot.y,
\t\t\t              m_vecAttachedRot.z);
\t\t}
\t}
}"""
assert att_old in obj_cpp, "SetAttachedObject/Vehicle stubs not found in object.cpp"
obj_cpp = obj_cpp.replace(att_old, att_new, 1)
open(p40, "w", encoding="utf-8").write(obj_cpp)

# 14d. game/util.cpp: harden ObjectMaterialCallBack and apply ARGB m_dwMaterialColor (needed for ColorMatch and colored objects)
p41 = "app/src/main/cpp/samp/game/util.cpp"
ut_cpp = open(p41, encoding="utf-8", errors="ignore").read().replace("\r\n", "\n")
omc_old = """RpAtomic* ObjectMaterialCallBack(RpAtomic* rpAtomic, CObject* pObject)
{
    if(!pObject) return rpAtomic;
    int iTotalEntries = rpAtomic->geometry->matList.numMaterials;
    if (iTotalEntries > 16) iTotalEntries = 16; // fix fucking bug :|
    for (int i = 0; i < iTotalEntries; i++)
    {
        if(pObject->m_MaterialTexture[i])
            rpAtomic->geometry->matList.materials[i]->texture = (RwTexture*)pObject->m_MaterialTexture[i];
            /*material->color.red = pObject->m_dwMaterialColor[i]->red;
            material->color.green = pObject->m_dwMaterialColor[i]->green;
            material->color.blue = pObject->m_dwMaterialColor[i]->blue;
            material->color.alpha = pObject->m_dwMaterialColor[i]->alpha;*/
    }

    return rpAtomic;
}"""
omc_new = """RpAtomic* ObjectMaterialCallBack(RpAtomic* rpAtomic, CObject* pObject)
{
    if (!pObject || !rpAtomic || rpAtomic->object.object.type != 1 || !rpAtomic->geometry || !rpAtomic->geometry->matList.materials)
        return rpAtomic;
    int iTotalEntries = rpAtomic->geometry->matList.numMaterials;
    if (iTotalEntries > 16) iTotalEntries = 16;
    for (int i = 0; i < iTotalEntries; i++)
    {
        RpMaterial* mat = rpAtomic->geometry->matList.materials[i];
        if (!mat) continue;
        if (pObject->m_MaterialTexture[i])
            mat->texture = (RwTexture*)pObject->m_MaterialTexture[i];
        if (pObject->m_dwMaterialColor[i] != 0)
        {
            uint32_t c = pObject->m_dwMaterialColor[i];
            mat->color.alpha = static_cast<uint8_t>((c >> 24) & 0xFF);
            mat->color.red   = static_cast<uint8_t>((c >> 16) & 0xFF);
            mat->color.green = static_cast<uint8_t>((c >> 8) & 0xFF);
            mat->color.blue  = static_cast<uint8_t>(c & 0xFF);
        }
    }

    return rpAtomic;
}"""
assert omc_old in ut_cpp, "ObjectMaterialCallBack not found in util.cpp"
ut_cpp = ut_cpp.replace(omc_old, omc_new, 1)
open(p41, "w", encoding="utf-8").write(ut_cpp)

# 14e. game/hooks.cpp: remove duplicate CObject::Render hook at end of InstallHooks()
p42 = "app/src/main/cpp/samp/game/hooks.cpp"
hk2 = open(p42, encoding="utf-8", errors="ignore").read().replace("\r\n", "\n")
dup_hook = '    CHook::InlineHook("_ZN7CObject6RenderEv", &CObject_Render_hook, & CObject_Render);\n\n    //CHook::InlineHook("_Z16_rxPacketDestroyP8RxPacket"'
assert dup_hook in hk2, "Duplicate CObject::Render hook not found in hooks.cpp"
hk2 = hk2.replace(dup_hook, '    // Duplicate CObject::Render hook removed (already installed above)\n\n    //CHook::InlineHook("_Z16_rxPacketDestroyP8RxPacket"', 1)
open(p42, "w", encoding="utf-8").write(hk2)

# 14f. game/playerped.cpp: forward SetSkillLevel -> SetWeaponSkill + null-guard AttachObject
p43 = "app/src/main/cpp/samp/game/playerped.cpp"
pp2 = open(p43, encoding="utf-8", errors="ignore").read().replace("\r\n", "\n")
ssl_old = "void CPlayerPed::SetSkillLevel(int iSkillID, int iLevel)\n{\n\n}"
ssl_new = "void CPlayerPed::SetSkillLevel(int iSkillID, int iLevel)\n{\n    SetWeaponSkill(static_cast<uint32_t>(iSkillID), static_cast<uint16_t>(iLevel));\n}"
assert ssl_old in pp2, "SetSkillLevel stub not found in playerped.cpp"
pp2 = pp2.replace(ssl_old, ssl_new, 1)

ao_old = "    attach.pObject = new CObject(pInfo->dwModelId, vecPos, vecRot, 200.0f, 1);\n    attach.pObject->m_pEntity->m_bUsesCollision = false;"
ao_new = """    attach.pObject = new CObject(pInfo->dwModelId, vecPos, vecRot, 200.0f, 1);
    if (attach.pObject && attach.pObject->m_pEntity) {
        attach.pObject->m_pEntity->m_bUsesCollision = false;
    }"""
assert ao_old in pp2, "AttachObject pObject deref not found in playerped.cpp"
pp2 = pp2.replace(ao_old, ao_new, 1)
open(p43, "w", encoding="utf-8").write(pp2)

# 14g. game/game.cpp: implement 64-bit CGame::DisableEnterExits() (mp_poolEntryExits @ 0x9740B8, stride 0x40, flags @ +0x30)
p44 = "app/src/main/cpp/samp/game/game.cpp"
gm2 = open(p44, encoding="utf-8", errors="ignore").read().replace("\r\n", "\n")
dee_old = """void CGame::DisableEnterExits()
{
\t//dangerous 32bit"""
dee_new = """void CGame::DisableEnterExits()
{
#if !VER_x32
\tuintptr_t pPool = *(uintptr_t*)(g_libGTASA + 0x9740B8); // CEntryExitManager::mp_poolEntryExits
\tif (pPool) {
\t\tuintptr_t pObjects = *(uintptr_t*)(pPool + 0x0);
\t\tuintptr_t pFlags   = *(uintptr_t*)(pPool + 0x8);
\t\tint32_t   nSize    = *(int32_t*)(pPool + 0x10);
\t\tif (pObjects && pFlags && nSize > 0 && nSize < 4096) {
\t\t\tfor (int32_t i = 0; i < nSize; i++) {
\t\t\t\tif (((int8_t*)pFlags)[i] >= 0) {
\t\t\t\t\t*(uint16_t*)(pObjects + static_cast<size_t>(i) * 0x40 + 0x30) = 0;
\t\t\t\t}
\t\t\t}
\t\t}
\t}
#endif
\t//dangerous 32bit"""
assert dee_old in gm2, "DisableEnterExits not found in game.cpp"
gm2 = gm2.replace(dee_old, dee_new, 1)
open(p44, "w", encoding="utf-8").write(gm2)

# 14h. net/playerbubblepool.cpp & gui/gui.cpp: fix ChatBubble safety/rendering & draw bubbles in UI::drawList()
p45 = "app/src/main/cpp/samp/net/playerbubblepool.cpp"
pb_cpp = open(p45, encoding="utf-8", errors="ignore").read().replace("\r\n", "\n")
assert "PlayerBubbleStruct *CPlayerBubblePool::New(PLAYERID playerId, const char *text, uint32_t color, float distance, uint32_t time)\n{" in pb_cpp, "New not found in playerbubblepool.cpp"
pb_cpp = pb_cpp.replace(
    "PlayerBubbleStruct *CPlayerBubblePool::New(PLAYERID playerId, const char *text, uint32_t color, float distance, uint32_t time)\n{",
    "PlayerBubbleStruct *CPlayerBubblePool::New(PLAYERID playerId, const char *text, uint32_t color, float distance, uint32_t time)\n{\n    if (playerId >= MAX_PLAYERS || !text) return nullptr;",
    1,
)
assert "    strcpy(playerBubbleStruct->szText, GText.c_str());" in pb_cpp, "strcpy not found in playerbubblepool.cpp"
pb_cpp = pb_cpp.replace(
    "    strcpy(playerBubbleStruct->szText, GText.c_str());",
    "    strncpy(playerBubbleStruct->szText, GText.c_str(), sizeof(playerBubbleStruct->szText) - 1);\n    playerBubbleStruct->szText[sizeof(playerBubbleStruct->szText) - 1] = '\\0';",
    1,
)
assert "        delete m_pPlayerBubble[playerId];\n        m_bSlotState[playerId] = false;" in pb_cpp, "Delete not found in playerbubblepool.cpp"
pb_cpp = pb_cpp.replace(
    "        delete m_pPlayerBubble[playerId];\n        m_bSlotState[playerId] = false;",
    "        delete m_pPlayerBubble[playerId];\n        m_pPlayerBubble[playerId] = nullptr;\n        m_bSlotState[playerId] = false;",
    1,
)
assert "                                if (Out.z < 1.0f) {\n                                    return;\n                                }" in pb_cpp, "Out.z return bug not found in playerbubblepool.cpp"
pb_cpp = pb_cpp.replace(
    "                                if (Out.z < 1.0f) {\n                                    return;\n                                }",
    "                                if (Out.z < 1.0f) {\n                                    continue;\n                                }",
    1,
)
open(p45, "w", encoding="utf-8").write(pb_cpp)

p46 = "app/src/main/cpp/samp/gui/gui.cpp"
gui_cpp = open(p46, encoding="utf-8", errors="ignore").read().replace("\r\n", "\n")
assert "    if (pPlayerTags) pPlayerTags->Render(renderer());" in gui_cpp, "pPlayerTags->Render not found in gui.cpp"
gui_cpp = gui_cpp.replace(
    "    if (pPlayerTags) pPlayerTags->Render(renderer());",
    "    if (pPlayerTags) pPlayerTags->Render(renderer());\n    if (pNetGame && pNetGame->GetPlayerBubblePool()) pNetGame->GetPlayerBubblePool()->Render(renderer());",
    1,
)
open(p46, "w", encoding="utf-8").write(gui_cpp)

# 14i. net/netrpc.cpp: enable RPC_SetPlayerSkillLevel, WorldPlayerAdd SetSkillLevel, and RPC_ChatBubble
p47 = "app/src/main/cpp/samp/net/netrpc.cpp"
nr_cpp = open(p47, encoding="utf-8", errors="ignore").read().replace("\r\n", "\n")
assert "\t\t\t\t\t\t//pPlayerPed->SetSkillLevel(i, wUnkData[i]);" in nr_cpp, "WorldPlayerAdd SetSkillLevel not found in netrpc.cpp"
nr_cpp = nr_cpp.replace(
    "\t\t\t\t\t\t//pPlayerPed->SetSkillLevel(i, wUnkData[i]);",
    "\t\t\t\t\t\tpPlayerPed->SetSkillLevel(i, wUnkData[i]);",
    1,
)
sk_old = """\t\tif(playerId == pPlayerPool->GetLocalPlayerID())
\t\t\tpPlayerPool->GetLocalPlayer()->GetPlayerPed()->SetWeaponSkill(ucSkillType, uiSkillLevel);
\t\telse if(pPlayerPool->GetSlotState(playerId))
\t\t\tpPlayerPool->GetAt(playerId)->GetPlayerPed()->SetWeaponSkill(ucSkillType, uiSkillLevel);;"""
sk_new = """\t\tif(playerId == pPlayerPool->GetLocalPlayerID()) {
\t\t\tif (pPlayerPool->GetLocalPlayer() && pPlayerPool->GetLocalPlayer()->GetPlayerPed())
\t\t\t\tpPlayerPool->GetLocalPlayer()->GetPlayerPed()->SetWeaponSkill(ucSkillType, uiSkillLevel);
\t\t}
\t\telse if(pPlayerPool->GetSlotState(playerId)) {
\t\t\tif (pPlayerPool->GetAt(playerId) && pPlayerPool->GetAt(playerId)->GetPlayerPed())
\t\t\t\tpPlayerPool->GetAt(playerId)->GetPlayerPed()->SetWeaponSkill(ucSkillType, uiSkillLevel);
\t\t}"""
assert sk_old in nr_cpp, "SetPlayerSkillLevel body not found in netrpc.cpp"
nr_cpp = nr_cpp.replace(sk_old, sk_new, 1)
assert "\t// RPC_SetPlayerSkillLevel" in nr_cpp, "// RPC_SetPlayerSkillLevel not found in netrpc.cpp"
nr_cpp = nr_cpp.replace(
    "\t// RPC_SetPlayerSkillLevel",
    "\tpRakClient->RegisterAsRemoteProcedureCall(&RPC_SetPlayerSkillLevel, SetPlayerSkillLevel);",
    1,
)
assert "\t//pRakClient->RegisterAsRemoteProcedureCall(&RPC_ChatBubble, ChatBubble);" in nr_cpp, "// ChatBubble register not found in netrpc.cpp"
nr_cpp = nr_cpp.replace(
    "\t//pRakClient->RegisterAsRemoteProcedureCall(&RPC_ChatBubble, ChatBubble);",
    "\tpRakClient->RegisterAsRemoteProcedureCall(&RPC_ChatBubble, ChatBubble);",
    1,
)
assert "\t//pRakClient->UnregisterAsRemoteProcedureCall(&RPC_ChatBubble);" in nr_cpp, "// ChatBubble unregister not found in netrpc.cpp"
nr_cpp = nr_cpp.replace(
    "\t//pRakClient->UnregisterAsRemoteProcedureCall(&RPC_ChatBubble);",
    "\tpRakClient->UnregisterAsRemoteProcedureCall(&RPC_ChatBubble);\n\tpRakClient->UnregisterAsRemoteProcedureCall(&RPC_SetPlayerSkillLevel);",
    1,
)
open(p47, "w", encoding="utf-8").write(nr_cpp)

# 14j. game/actor.cpp: implement CActor::ClearAnimation() safely
p48 = "app/src/main/cpp/samp/game/actor.cpp"
ac_cpp = open(p48, encoding="utf-8", errors="ignore").read().replace("\r\n", "\n")
ca_old = """void CActor::ClearAnimation()
{
\tif (m_pPed) {
\t\t// CPedIntelligence::FlushImmediately
\t\t//((void (*)(PED_TASKS_TYPE*, bool))(g_libGTASA + 0x4C0A44 + 1))(m_pPed->Tasks, true);
\t}
}"""
ca_new = """void CActor::ClearAnimation()
{
\tif (m_pPed && GamePool_Ped_GetAt(m_dwGTAId)) {
\t\tScriptCommand(&clear_char_tasks_immediately, m_dwGTAId);
\t}
}"""
assert ca_old in ac_cpp, "CActor::ClearAnimation not found in actor.cpp"
ac_cpp = ac_cpp.replace(ca_old, ca_new, 1)
open(p48, "w", encoding="utf-8").write(ac_cpp)

# 14k. net/scriptrpc.cpp: ScrCreateObject multi-material loop, ScrSetObjectMaterial, ScrSetObjectPos, ScrSetObjectRotation,
#      ScrMoveObject, ScrStopObject, ScrAttachObjectToPlayer, ScrSetPlayerAttachedObject,
#      ScrApplyActorAnimation..Health, ScrSetPlayerDrunkLevel
p49 = "app/src/main/cpp/samp/net/scriptrpc.cpp"
sr2 = open(p49, encoding="utf-8", errors="ignore").read().replace("\r\n", "\n")

# Multi-material loop in ScrCreateObject
sco_mat_old = """\tuint8_t byteMaterialsCount;
\tbsData.Read(byteMaterialsCount);
\tif (byteMaterialsCount > 0)
\t{"""
sco_mat_new = """\tuint8_t byteMaterialsCount = 0;
\tbsData.Read(byteMaterialsCount);
\tfor (uint8_t byteMatIdx = 0; byteMatIdx < byteMaterialsCount && byteMatIdx < 16 && bsData.GetNumberOfUnreadBits() >= 8; byteMatIdx++)
\t{"""
assert sco_mat_old in sr2, "ScrCreateObject byteMaterialsCount block not found in scriptrpc.cpp"
sr2 = sr2.replace(sco_mat_old, sco_mat_new, 1)

# Uncomment & harden ScrSetObjectMaterial
som_old = """void ScrSetObjectMaterial(RPCParameters* rpcParams)
{
\t/*"""
som_end_old = """\t\t\t}
\t\t}
\t}
\t*/
}"""
assert som_old in sr2 and som_end_old in sr2, "ScrSetObjectMaterial comment block not found in scriptrpc.cpp"
sr2 = sr2.replace(som_old, "void ScrSetObjectMaterial(RPCParameters* rpcParams)\n{", 1)
sr2 = sr2.replace(som_end_old, "\t\t\t}\n\t\t}\n\t}\n}", 1)
assert "\tCObject* pObject = pObjectPool->GetAt(ObjectID);" in sr2, "pObjectPool->GetAt not found in ScrSetObjectMaterial"
sr2 = sr2.replace(
    "\tCObject* pObject = pObjectPool->GetAt(ObjectID);",
    "\tif (!pObjectPool) return;\n\tCObject* pObject = pObjectPool->GetAt(ObjectID);\n\tif (!pObject) return;",
    1,
)
assert "\t\tbsData.Read(fontname, byteLength);\n\t\tbsData.Read(byteFontSize);" in sr2, "fontname read not found in ScrSetObjectMaterial"
sr2 = sr2.replace(
    "\t\tbsData.Read(fontname, byteLength);\n\t\tbsData.Read(byteFontSize);",
    "\t\tbsData.Read(fontname, byteLength);\n\t\tfontname[byteLength] = '\\0';\n\t\tbsData.Read(byteFontSize);",
    1,
)

# ScrSetObjectPos & ScrSetObjectRotation
sop_old = """void ScrSetObjectPos(RPCParameters* rpcParams)
{

}
// 0.3.7
void ScrSetObjectRotation(RPCParameters* rpcParams)
{

}"""
sop_new = """void ScrSetObjectPos(RPCParameters* rpcParams)
{
\tunsigned char* Data = reinterpret_cast<unsigned char*>(rpcParams->input);
\tint iBitLength = rpcParams->numberOfBitsOfData;
\tif (!Data || iBitLength <= 0 || !pNetGame) return;

\tOBJECTID ObjectID;
\tfloat fX, fY, fZ;
\tRakNet::BitStream bsData(Data, (iBitLength / 8) + 1, false);
\tbsData.Read(ObjectID);
\tbsData.Read(fX);
\tbsData.Read(fY);
\tbsData.Read(fZ);

\tCObjectPool* pObjectPool = pNetGame->GetObjectPool();
\tif (pObjectPool) {
\t\tCObject* pObject = pObjectPool->GetAt(ObjectID);
\t\tif (pObject) pObject->SetPos(fX, fY, fZ);
\t}
}
// 0.3.7
void ScrSetObjectRotation(RPCParameters* rpcParams)
{
\tunsigned char* Data = reinterpret_cast<unsigned char*>(rpcParams->input);
\tint iBitLength = rpcParams->numberOfBitsOfData;
\tif (!Data || iBitLength <= 0 || !pNetGame) return;

\tOBJECTID ObjectID;
\tCVector vecRot;
\tRakNet::BitStream bsData(Data, (iBitLength / 8) + 1, false);
\tbsData.Read(ObjectID);
\tbsData.Read(vecRot.x);
\tbsData.Read(vecRot.y);
\tbsData.Read(vecRot.z);

\tCObjectPool* pObjectPool = pNetGame->GetObjectPool();
\tif (pObjectPool) {
\t\tCObject* pObject = pObjectPool->GetAt(ObjectID);
\t\tif (pObject) pObject->InstantRotate(vecRot.x, vecRot.y, vecRot.z);
\t}
}"""
assert sop_old in sr2, "ScrSetObjectPos/Rotation stubs not found in scriptrpc.cpp"
sr2 = sr2.replace(sop_old, sop_new, 1)

# ScrAttachObjectToPlayer
saop_old = """void ScrAttachObjectToPlayer(RPCParameters* rpcParams)
{

}"""
saop_new = """void ScrAttachObjectToPlayer(RPCParameters* rpcParams)
{
\tunsigned char* Data = reinterpret_cast<unsigned char*>(rpcParams->input);
\tint iBitLength = rpcParams->numberOfBitsOfData;
\tif (!Data || iBitLength <= 0 || !pNetGame) return;

\tOBJECTID ObjectID;
\tPLAYERID PlayerID;
\tfloat fOffsetX, fOffsetY, fOffsetZ, fRotX, fRotY, fRotZ;
\tRakNet::BitStream bsData(Data, (iBitLength / 8) + 1, false);
\tbsData.Read(ObjectID);
\tbsData.Read(PlayerID);
\tbsData.Read(fOffsetX);
\tbsData.Read(fOffsetY);
\tbsData.Read(fOffsetZ);
\tbsData.Read(fRotX);
\tbsData.Read(fRotY);
\tbsData.Read(fRotZ);

\tCObjectPool* pObjectPool = pNetGame->GetObjectPool();
\tCPlayerPool* pPlayerPool = pNetGame->GetPlayerPool();
\tif (!pObjectPool || !pPlayerPool) return;
\tCObject* pObject = pObjectPool->GetAt(ObjectID);
\tif (!pObject || !pObject->m_pEntity) return;

\tCPlayerPed* pPlayerPed = nullptr;
\tif (PlayerID == pPlayerPool->GetLocalPlayerID()) {
\t\tif (pPlayerPool->GetLocalPlayer()) pPlayerPed = pPlayerPool->GetLocalPlayer()->GetPlayerPed();
\t} else if (pPlayerPool->GetSlotState(PlayerID)) {
\t\tif (pPlayerPool->GetAt(PlayerID)) pPlayerPed = pPlayerPool->GetAt(PlayerID)->GetPlayerPed();
\t}
\tif (pPlayerPed && pPlayerPed->m_pPed && GamePool_Object_GetAt(pObject->m_dwGTAId) && GamePool_Ped_GetAt(pPlayerPed->m_dwGTAId)) {
\t\tScriptCommand(&attach_object_to_actor, pObject->m_dwGTAId, pPlayerPed->m_dwGTAId, fOffsetX, fOffsetY, fOffsetZ, fRotX, fRotY, fRotZ);
\t}
}"""
assert saop_old in sr2, "ScrAttachObjectToPlayer stub not found in scriptrpc.cpp"
sr2 = sr2.replace(saop_old, saop_new, 1)

# ScrSetPlayerAttachedObject + all 5 Actor RPCs
sao_act_old = """void ScrSetPlayerAttachedObject(RPCParameters* rpcParams)
{

}
// 0.3.7
void ScrApplyActorAnimation(RPCParameters* rpcParams)
{

}
// 0.3.7
void ScrClearActorAnimation(RPCParameters* rpcParams)
{

}
// 0.3.7
void ScrSetActorFacingAngle(RPCParameters* rpcParams)
{

}
// 0.3.7
void ScrSetActorPos(RPCParameters* rpcParams)
{

}
// 0.3.7
void ScrSetActorHealth(RPCParameters* rpcParams)
{

}"""
sao_act_new = """void ScrSetPlayerAttachedObject(RPCParameters* rpcParams)
{
\tunsigned char* Data = reinterpret_cast<unsigned char*>(rpcParams->input);
\tint iBitLength = rpcParams->numberOfBitsOfData;
\tif (!Data || iBitLength <= 0 || !pNetGame) return;

\tPLAYERID PlayerID;
\tuint32_t dwIndex;
\tbool bCreate = false;
\tRakNet::BitStream bsData(Data, (iBitLength / 8) + 1, false);
\tbsData.Read(PlayerID);
\tbsData.Read(dwIndex);
\tbsData.Read(bCreate);

\tif (dwIndex >= 10) return;

\tCPlayerPool* pPlayerPool = pNetGame->GetPlayerPool();
\tif (!pPlayerPool) return;

\tCPlayerPed* pPlayerPed = nullptr;
\tif (PlayerID == pPlayerPool->GetLocalPlayerID()) {
\t\tif (pPlayerPool->GetLocalPlayer()) pPlayerPed = pPlayerPool->GetLocalPlayer()->GetPlayerPed();
\t} else if (pPlayerPool->GetSlotState(PlayerID)) {
\t\tif (pPlayerPool->GetAt(PlayerID)) pPlayerPed = pPlayerPool->GetAt(PlayerID)->GetPlayerPed();
\t}
\tif (!pPlayerPed || !pPlayerPed->m_pPed) return;

\tif (!bCreate) {
\t\tpPlayerPed->DeattachObject(static_cast<int>(dwIndex));
\t\treturn;
\t}

\tATTACHED_OBJECT_INFO info;
\tmemset(&info, 0, sizeof(info));
\tbsData.Read(reinterpret_cast<char*>(&info), sizeof(ATTACHED_OBJECT_INFO));
\tpPlayerPed->AttachObject(&info, static_cast<int>(dwIndex));
}
// 0.3.7
void ScrApplyActorAnimation(RPCParameters* rpcParams)
{
\tunsigned char* Data = reinterpret_cast<unsigned char*>(rpcParams->input);
\tint iBitLength = rpcParams->numberOfBitsOfData;
\tif (!Data || iBitLength <= 0 || !pNetGame) return;

\tPLAYERID ActorID;
\tuint8_t byteLibLen = 0, byteNameLen = 0;
\tchar szAnimLib[256] = {};
\tchar szAnimName[256] = {};
\tfloat fDelta = 4.1f;
\tbool bLoop = false, bLockX = false, bLockY = false, bFreeze = false;
\tuint32_t dwTime = 0;

\tRakNet::BitStream bsData(Data, (iBitLength / 8) + 1, false);
\tbsData.Read(ActorID);
\tbsData.Read(byteLibLen);
\tbsData.Read(szAnimLib, byteLibLen);
\tszAnimLib[byteLibLen] = '\\0';
\tbsData.Read(byteNameLen);
\tbsData.Read(szAnimName, byteNameLen);
\tszAnimName[byteNameLen] = '\\0';
\tbsData.Read(fDelta);
\tbsData.Read(bLoop);
\tbsData.Read(bLockX);
\tbsData.Read(bLockY);
\tbsData.Read(bFreeze);
\tbsData.Read(dwTime);

\tCActorPool* pActorPool = pNetGame->GetActorPool();
\tif (pActorPool) {
\t\tCActor* pActor = pActorPool->GetAt(ActorID);
\t\tif (pActor) {
\t\t\tpActor->ApplyAnimation(szAnimName, szAnimLib, fDelta, bLoop, bLockX, bLockY, bFreeze, static_cast<int>(dwTime));
\t\t}
\t}
}
// 0.3.7
void ScrClearActorAnimation(RPCParameters* rpcParams)
{
\tunsigned char* Data = reinterpret_cast<unsigned char*>(rpcParams->input);
\tint iBitLength = rpcParams->numberOfBitsOfData;
\tif (!Data || iBitLength <= 0 || !pNetGame) return;

\tPLAYERID ActorID;
\tRakNet::BitStream bsData(Data, (iBitLength / 8) + 1, false);
\tbsData.Read(ActorID);

\tCActorPool* pActorPool = pNetGame->GetActorPool();
\tif (pActorPool) {
\t\tCActor* pActor = pActorPool->GetAt(ActorID);
\t\tif (pActor) pActor->ClearAnimation();
\t}
}
// 0.3.7
void ScrSetActorFacingAngle(RPCParameters* rpcParams)
{
\tunsigned char* Data = reinterpret_cast<unsigned char*>(rpcParams->input);
\tint iBitLength = rpcParams->numberOfBitsOfData;
\tif (!Data || iBitLength <= 0 || !pNetGame) return;

\tPLAYERID ActorID;
\tfloat fAngle = 0.0f;
\tRakNet::BitStream bsData(Data, (iBitLength / 8) + 1, false);
\tbsData.Read(ActorID);
\tbsData.Read(fAngle);

\tCActorPool* pActorPool = pNetGame->GetActorPool();
\tif (pActorPool) {
\t\tCActor* pActor = pActorPool->GetAt(ActorID);
\t\tif (pActor) pActor->ForceTargetRotation(fAngle);
\t}
}
// 0.3.7
void ScrSetActorPos(RPCParameters* rpcParams)
{
\tunsigned char* Data = reinterpret_cast<unsigned char*>(rpcParams->input);
\tint iBitLength = rpcParams->numberOfBitsOfData;
\tif (!Data || iBitLength <= 0 || !pNetGame) return;

\tPLAYERID ActorID;
\tfloat fX = 0.0f, fY = 0.0f, fZ = 0.0f;
\tRakNet::BitStream bsData(Data, (iBitLength / 8) + 1, false);
\tbsData.Read(ActorID);
\tbsData.Read(fX);
\tbsData.Read(fY);
\tbsData.Read(fZ);

\tCActorPool* pActorPool = pNetGame->GetActorPool();
\tif (pActorPool) {
\t\tCActor* pActor = pActorPool->GetAt(ActorID);
\t\tif (pActor && pActor->m_pPed) pActor->m_pPed->SetPosn(fX, fY, fZ);
\t}
}
// 0.3.7
void ScrSetActorHealth(RPCParameters* rpcParams)
{
\tunsigned char* Data = reinterpret_cast<unsigned char*>(rpcParams->input);
\tint iBitLength = rpcParams->numberOfBitsOfData;
\tif (!Data || iBitLength <= 0 || !pNetGame) return;

\tPLAYERID ActorID;
\tfloat fHealth = 100.0f;
\tRakNet::BitStream bsData(Data, (iBitLength / 8) + 1, false);
\tbsData.Read(ActorID);
\tbsData.Read(fHealth);

\tCActorPool* pActorPool = pNetGame->GetActorPool();
\tif (pActorPool) {
\t\tCActor* pActor = pActorPool->GetAt(ActorID);
\t\tif (pActor) pActor->SetHealth(fHealth);
\t}
}"""
assert sao_act_old in sr2, "AttachedObject/Actor stubs not found in scriptrpc.cpp"
sr2 = sr2.replace(sao_act_old, sao_act_new, 1)

# ScrMoveObject, ScrStopObject, and ScrSetPlayerDrunkLevel
mv_old = """void ScrMoveObject(RPCParameters* rpcParams)
{

}
// 0.3.7
void ScrStopObject(RPCParameters* rpcParams)
{

}"""
mv_new = """void ScrMoveObject(RPCParameters* rpcParams)
{
\tunsigned char* Data = reinterpret_cast<unsigned char*>(rpcParams->input);
\tint iBitLength = rpcParams->numberOfBitsOfData;
\tif (!Data || iBitLength <= 0 || !pNetGame) return;

\tOBJECTID ObjectID;
\tfloat fFromX, fFromY, fFromZ;
\tfloat fToX, fToY, fToZ;
\tfloat fSpeed = 0.0f;
\tfloat fRotX = -1000.0f, fRotY = -1000.0f, fRotZ = -1000.0f;

\tRakNet::BitStream bsData(Data, (iBitLength / 8) + 1, false);
\tbsData.Read(ObjectID);
\tbsData.Read(fFromX);
\tbsData.Read(fFromY);
\tbsData.Read(fFromZ);
\tbsData.Read(fToX);
\tbsData.Read(fToY);
\tbsData.Read(fToZ);
\tbsData.Read(fSpeed);
\tif (bsData.GetNumberOfUnreadBits() >= 96) {
\t\tbsData.Read(fRotX);
\t\tbsData.Read(fRotY);
\t\tbsData.Read(fRotZ);
\t}

\tCObjectPool* pObjectPool = pNetGame->GetObjectPool();
\tif (pObjectPool) {
\t\tCObject* pObject = pObjectPool->GetAt(ObjectID);
\t\tif (pObject) {
\t\t\tpObject->MoveTo(fToX, fToY, fToZ, fSpeed, fRotX, fRotY, fRotZ);
\t\t}
\t}
}
// 0.3.7
void ScrStopObject(RPCParameters* rpcParams)
{
\tunsigned char* Data = reinterpret_cast<unsigned char*>(rpcParams->input);
\tint iBitLength = rpcParams->numberOfBitsOfData;
\tif (!Data || iBitLength <= 0 || !pNetGame) return;

\tOBJECTID ObjectID;
\tRakNet::BitStream bsData(Data, (iBitLength / 8) + 1, false);
\tbsData.Read(ObjectID);

\tCObjectPool* pObjectPool = pNetGame->GetObjectPool();
\tif (pObjectPool) {
\t\tCObject* pObject = pObjectPool->GetAt(ObjectID);
\t\tif (pObject) pObject->StopMoving();
\t}
}
// 0.3.7
void ScrSetPlayerDrunkLevel(RPCParameters* rpcParams)
{
\tunsigned char* Data = reinterpret_cast<unsigned char*>(rpcParams->input);
\tint iBitLength = rpcParams->numberOfBitsOfData;
\tif (!Data || iBitLength <= 0 || !pNetGame) return;

\tint32_t iDrunkLevel = 0;
\tRakNet::BitStream bsData(Data, (iBitLength / 8) + 1, false);
\tbsData.Read(iDrunkLevel);
\tif (iDrunkLevel < 0) iDrunkLevel = 0;

\tCPlayerPool* pPlayerPool = pNetGame->GetPlayerPool();
\tif (pPlayerPool && pPlayerPool->GetLocalPlayer() && pPlayerPool->GetLocalPlayer()->GetPlayerPed()) {
\t\tpPlayerPool->GetLocalPlayer()->GetPlayerPed()->SetDrunkLevel(static_cast<uint32_t>(iDrunkLevel));
\t}
}"""
assert mv_old in sr2, "ScrMoveObject/StopObject stubs not found in scriptrpc.cpp"
sr2 = sr2.replace(mv_old, mv_new, 1)

assert "\t// RPC_ScrSetPlayerDrunkLevel" in sr2, "// RPC_ScrSetPlayerDrunkLevel not found in scriptrpc.cpp"
sr2 = sr2.replace(
    "\t// RPC_ScrSetPlayerDrunkLevel",
    "\tpRakClient->RegisterAsRemoteProcedureCall(&RPC_ScrSetPlayerDrunkLevel, ScrSetPlayerDrunkLevel);",
    1,
)
sr2 = sr2.replace(
    "\tpRakClient->UnregisterAsRemoteProcedureCall(&RPC_ScrSetShopName);",
    "\tpRakClient->UnregisterAsRemoteProcedureCall(&RPC_ScrSetShopName);\n\tpRakClient->UnregisterAsRemoteProcedureCall(&RPC_ScrSetPlayerDrunkLevel);",
    1,
)
open(p49, "w", encoding="utf-8").write(sr2)

print("Patched Priority 1+2 Moz RP features: Pickups PickedUp, MoveObject/SetObjectPos/Rot/AttachToVehicle/Player, SetObjectMaterial+Color, WeaponSkills, ChatBubble, AttachedObjects, DisableEnterExits64, Actors, DrunkLevel")

print("Patched heap-corruption/double-free fixes (CTextDraw, DestroyTextDrawTexture, CObject, _RwTextureDestroy_hook, CTextDrawPool, Encoding::utf2cp, LogVoice)")

print("Patched full SampVoice VoIP client (imguiwrapper, Samp, Network, MicroIcon, SpeakerList, Plugin, voicebutton, settings)")

print("Patched Portuguese CP1252 encoding (encoding.cpp, DialogManager.java), dialog.xml, and GTA SA app icon")
print("Patched ScriptCommand 32-bit ref writes (fixes RaceCheckpoint -> m_bInputEnable overflow)")
print("Patched scriptrpc.cpp, object.cpp, materialtextgenerator.cpp, game.cpp, radarcolors.cpp, hooks.cpp, textdraw.cpp, font.cpp, playerped.cpp successfully")
