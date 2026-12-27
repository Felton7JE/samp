import os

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
\t\tif (m_MaterialTexture[i]) { RwTextureDestroy(reinterpret_cast<RwTexture*>(m_MaterialTexture[i])); m_MaterialTexture[i] = 0; }
\t\tif (m_MaterialTextTexture[i]) { RwTextureDestroy(reinterpret_cast<RwTexture*>(m_MaterialTextTexture[i])); m_MaterialTextTexture[i] = 0; }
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
open(p6, "w", encoding="utf-8").write(h)

# Fix uninitialized RwTexture* tex in LoadFromTxdSlot (textdraw.cpp) which caused SIGSEGV,
# and guard Draw()/DrawTextured()/DrawDefault() against invalid slot (-1) or dwStyle > 3 (e.g. model preview dwStyle == 5)
p7 = "app/src/main/cpp/samp/game/textdraw.cpp"
td_cpp = open(p7, encoding="utf-8", errors="ignore").read()
assert "RwTexture* tex;" in td_cpp, "RwTexture* tex; not found in textdraw.cpp"
td_cpp = td_cpp.replace("RwTexture* tex;", "RwTexture* tex = nullptr;", 1)
assert "void CTextDraw::Draw()\n{" in td_cpp, "CTextDraw::Draw not found"
td_cpp = td_cpp.replace(
    "void CTextDraw::Draw()\n{",
    "void CTextDraw::Draw()\n{\n    if (m_TextDrawData.dwStyle == 5) return;\n    if (m_TextDrawData.dwStyle == 4 && m_TextDrawData.iTextureSlot < 0) return;",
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
    "void CTextDraw::DrawTextured()\n{\n    if (m_TextDrawData.iTextureSlot < 0) return;",
    1,
)
open(p7, "w", encoding="utf-8").write(td_cpp)

# Fix wrong CFont::SetWrapX offset in font.cpp (0x6CF0B0 jumped into CPlane::PreRender -> FxSystem_c::AddParticle crash!)
# Real _ZN5CFont8SetWrapxEf in GTA 2.11 libGame.so is 0x5D8108
p8 = "app/src/main/cpp/samp/game/font.cpp"
f_cpp = open(p8, encoding="utf-8", errors="ignore").read()
assert "0x6CF0B0" in f_cpp, "0x6CF0B0 not found in font.cpp"
f_cpp = f_cpp.replace("0x6CF0B0", "0x5D8108", 1)
open(p8, "w", encoding="utf-8").write(f_cpp)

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
print("Patched ScriptCommand 32-bit ref writes (fixes RaceCheckpoint -> m_bInputEnable overflow)")
print("Patched scriptrpc.cpp, object.cpp, materialtextgenerator.cpp, game.cpp, radarcolors.cpp, hooks.cpp, textdraw.cpp, font.cpp, playerped.cpp successfully")
