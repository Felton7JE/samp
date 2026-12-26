package com.gta.launcher.activity;

/**
 * Configuração central do Moz RP.
 * Cole aqui os links públicos do Cloudflare R2 quando fizer o upload dos .zip por GPU.
 */
public final class MozRpConfig {
    public static final String SERVER_NAME = "Moçambique Roleplay [Moz RP]";
    public static final String SERVER_IP = "188.165.192.24";
    public static final int SERVER_PORT = 5740;
    public static final String WEBSITE_URL = "https://site-mozrp.vercel.app";

    public static final String GTA_DIR = "/storage/emulated/0/GTA";

    // URLs diretas do Cloudflare R2 por GPU (deixe "" enquanto ainda não tiver subido)
    public static final String CACHE_URL_DEFAULT = "";
    public static final String CACHE_URL_POWERVR = "";
    public static final String CACHE_URL_MALI = "";
    public static final String CACHE_URL_ADRENO = "";

    public static final int CACHE_VERSION = 1;

    private MozRpConfig() {}

    public static String getCacheUrlForGpu(String gpuType) {
        if ("PowerVR".equals(gpuType) && !CACHE_URL_POWERVR.isEmpty()) return CACHE_URL_POWERVR;
        if ("Mali".equals(gpuType) && !CACHE_URL_MALI.isEmpty()) return CACHE_URL_MALI;
        if ("Adreno".equals(gpuType) && !CACHE_URL_ADRENO.isEmpty()) return CACHE_URL_ADRENO;
        return CACHE_URL_DEFAULT;
    }
}
