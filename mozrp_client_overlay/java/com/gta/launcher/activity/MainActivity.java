package com.gta.launcher.activity;

import android.Manifest;
import android.content.Intent;
import android.content.SharedPreferences;
import android.content.pm.PackageManager;
import android.net.Uri;
import android.opengl.EGL14;
import android.opengl.EGLConfig;
import android.opengl.EGLContext;
import android.opengl.EGLDisplay;
import android.opengl.EGLSurface;
import android.opengl.GLES20;
import android.graphics.Color;
import android.os.Build;
import android.os.Bundle;
import android.os.Environment;
import android.os.Handler;
import android.os.Looper;
import android.provider.Settings;
import android.text.InputType;
import android.util.TypedValue;
import android.view.View;
import android.view.ViewGroup;
import android.view.WindowManager;
import android.widget.Button;
import android.widget.EditText;
import android.widget.LinearLayout;
import android.widget.ProgressBar;
import android.widget.TextView;
import android.widget.Toast;

import androidx.activity.result.ActivityResultLauncher;
import androidx.activity.result.contract.ActivityResultContracts;
import androidx.appcompat.app.AppCompatActivity;
import androidx.core.content.ContextCompat;

import com.gta.game.R;
import com.gta.game.SAMP;

import java.io.BufferedInputStream;
import java.io.File;
import java.io.FileInputStream;
import java.io.FileOutputStream;
import java.io.InputStream;
import java.net.DatagramPacket;
import java.net.DatagramSocket;
import java.net.HttpURLConnection;
import java.net.InetAddress;
import java.net.URL;
import java.nio.ByteBuffer;
import java.nio.ByteOrder;
import java.nio.charset.StandardCharsets;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.zip.ZipEntry;
import java.util.zip.ZipInputStream;

public class MainActivity extends AppCompatActivity {

    private static final String PREFS = "mozrp_prefs";
    private static final String KEY_NICK = "nickname";
    private static final String KEY_SERVER = "server_address";
    private static final String KEY_CACHE_VER = "cache_version";

    private final Handler mainHandler = new Handler(Looper.getMainLooper());
    private final ExecutorService executor = Executors.newCachedThreadPool();

    private TextView tvAddress;
    private TextView tvServerStatus;
    private TextView tvGpuCacheStatus;
    private TextView tvDownloadStatus;
    private EditText etServerAddress;
    private EditText etNickname;
    private ProgressBar progressBar;
    private Button btnPlay;
    private Button btnImportZip;

    private String detectedGpu = "Auto";
    private String detectedRenderer = "Detectando...";
    private boolean busy = false;

    private final ActivityResultLauncher<String[]> requestStorageLauncher =
            registerForActivityResult(new ActivityResultContracts.RequestMultiplePermissions(), res -> {
                if (hasStoragePermission()) {
                    updateGpuAndCacheStatus();
                } else if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.R) {
                    requestManageStoragePermission();
                }
            });

    private final ActivityResultLauncher<Intent> manageStorageLauncher =
            registerForActivityResult(new ActivityResultContracts.StartActivityForResult(), res -> {
                updateGpuAndCacheStatus();
                if (hasStoragePermission()) ensureMicPermission();
            });

    private final ActivityResultLauncher<String[]> pickZipLauncher =
            registerForActivityResult(new ActivityResultContracts.OpenDocument(), uri -> {
                if (uri != null) {
                    importLocalZip(uri);
                }
            });

    @Override
    protected void onCreate(Bundle savedInstanceState) {
        super.onCreate(savedInstanceState);
        setContentView(R.layout.main_activity);
        setFullScreenMode();

        tvAddress = findViewById(R.id.tvAddress);
        tvServerStatus = findViewById(R.id.tvServerStatus);
        tvGpuCacheStatus = findViewById(R.id.tvGpuCacheStatus);
        tvDownloadStatus = findViewById(R.id.tvDownloadStatus);
        etNickname = findViewById(R.id.etNickname);
        progressBar = findViewById(R.id.progressBar);
        btnPlay = findViewById(R.id.btnPlay);
        btnImportZip = findViewById(R.id.btnImportZip);

        setupServerAddressField();

        SharedPreferences prefs = getSharedPreferences(PREFS, MODE_PRIVATE);
        String defaultAddr = MozRpConfig.SERVER_IP + ":" + MozRpConfig.SERVER_PORT;
        String savedAddr = prefs.getString(KEY_SERVER, defaultAddr);
        if (savedAddr == null || savedAddr.trim().isEmpty()) savedAddr = defaultAddr;
        String savedNick = prefs.getString(KEY_NICK, "");
        if (savedInstanceState != null) {
            savedAddr = savedInstanceState.getString("draft_server", savedAddr);
            savedNick = savedInstanceState.getString("draft_nick", savedNick);
        }
        etNickname.setText(savedNick);
        etServerAddress.setText(savedAddr);
        updateHeaderAddress(savedAddr);

        findViewById(R.id.btnRefresh).setOnClickListener(v -> {
            String[] parsed = parseServerAddress(false);
            if (parsed != null) {
                String norm = parsed[0] + ":" + parsed[1];
                getSharedPreferences(PREFS, MODE_PRIVATE).edit().putString(KEY_SERVER, norm).apply();
                updateHeaderAddress(norm);
            }
            queryServerStatus();
            updateGpuAndCacheStatus();
        });
        findViewById(R.id.btnWebsite).setOnClickListener(v ->
                startActivity(new Intent(Intent.ACTION_VIEW, Uri.parse(MozRpConfig.WEBSITE_URL))));
        btnImportZip.setOnClickListener(v -> {
            if (!ensureStoragePermission()) return;
            pickZipLauncher.launch(new String[]{"application/zip", "application/octet-stream", "*/*"});
        });
        btnPlay.setOnClickListener(v -> onPlayClicked());

        if (ensureStoragePermission()) {
            ensureMicPermission();
        }
        detectGpuAsync();
        queryServerStatus();
    }

    private void setupServerAddressField() {
        int resId = getResources().getIdentifier("etServerAddress", "id", getPackageName());
        if (resId != 0) {
            etServerAddress = findViewById(resId);
        }
        if (etServerAddress != null) return;

        ViewGroup parent = (ViewGroup) etNickname.getParent();
        if (!(parent instanceof LinearLayout)) return;
        LinearLayout container = (LinearLayout) parent;
        int nickIdx = container.indexOfChild(etNickname);
        int insertAt = Math.max(0, nickIdx - 1);

        TextView label = new TextView(this);
        label.setText("Servidor (IP:Porta)");
        label.setTextColor(Color.parseColor("#CBD5E1"));
        label.setTextSize(TypedValue.COMPLEX_UNIT_SP, 13f);
        LinearLayout.LayoutParams lpLabel = new LinearLayout.LayoutParams(
                LinearLayout.LayoutParams.MATCH_PARENT, LinearLayout.LayoutParams.WRAP_CONTENT);
        lpLabel.topMargin = dp(14);
        container.addView(label, insertAt, lpLabel);

        EditText et = new EditText(this);
        et.setBackgroundColor(Color.parseColor("#171C26"));
        et.setHint("Ex: 188.165.192.24:5978");
        et.setHintTextColor(Color.parseColor("#64748B"));
        et.setTextColor(Color.WHITE);
        et.setSingleLine(true);
        et.setInputType(InputType.TYPE_CLASS_TEXT | InputType.TYPE_TEXT_VARIATION_URI);
        et.setPadding(dp(12), 0, dp(12), 0);
        LinearLayout.LayoutParams lpEdit = new LinearLayout.LayoutParams(
                LinearLayout.LayoutParams.MATCH_PARENT, dp(48));
        lpEdit.topMargin = dp(6);
        container.addView(et, insertAt + 1, lpEdit);
        etServerAddress = et;
    }

    private int dp(int value) {
        return Math.round(TypedValue.applyDimension(
                TypedValue.COMPLEX_UNIT_DIP, value, getResources().getDisplayMetrics()));
    }

    private void updateHeaderAddress(String addr) {
        if (tvAddress != null) {
            tvAddress.setText(addr + " • SA-MP 2.11");
        }
    }

    private String[] parseServerAddress(boolean showToast) {
        String raw = etServerAddress != null ? etServerAddress.getText().toString().trim() : "";
        if (raw.isEmpty()) {
            return new String[]{MozRpConfig.SERVER_IP, String.valueOf(MozRpConfig.SERVER_PORT)};
        }
        String host = raw;
        int port = MozRpConfig.SERVER_PORT;
        int colon = raw.lastIndexOf(':');
        if (colon != -1) {
            host = raw.substring(0, colon).trim();
            String portStr = raw.substring(colon + 1).trim();
            try {
                port = Integer.parseInt(portStr);
            } catch (Exception e) {
                port = -1;
            }
        }
        if (host.isEmpty() || host.contains(" ") || port < 1 || port > 65535) {
            if (showToast) {
                Toast.makeText(this, "IP:Porta inválido (ex: 188.165.192.24:5978).", Toast.LENGTH_SHORT).show();
            }
            return null;
        }
        return new String[]{host, String.valueOf(port)};
    }

    private boolean hasStoragePermission() {
        if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.R) {
            return Environment.isExternalStorageManager();
        }
        return ContextCompat.checkSelfPermission(this, Manifest.permission.WRITE_EXTERNAL_STORAGE)
                == PackageManager.PERMISSION_GRANTED;
    }

    private boolean ensureStoragePermission() {
        if (hasStoragePermission()) return true;
        if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.R) {
            requestManageStoragePermission();
        } else {
            requestStorageLauncher.launch(new String[]{
                    Manifest.permission.READ_EXTERNAL_STORAGE,
                    Manifest.permission.WRITE_EXTERNAL_STORAGE
            });
        }
        return false;
    }

    private void ensureMicPermission() {
        try {
            if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.M
                    && checkSelfPermission(Manifest.permission.RECORD_AUDIO) != PackageManager.PERMISSION_GRANTED) {
                requestPermissions(new String[]{Manifest.permission.RECORD_AUDIO}, 101);
            }
        } catch (Exception ignored) {
        }
    }

    private void requestManageStoragePermission() {
        if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.R) {
            try {
                Intent i = new Intent(Settings.ACTION_MANAGE_APP_ALL_FILES_ACCESS_PERMISSION);
                i.setData(Uri.parse("package:" + getPackageName()));
                manageStorageLauncher.launch(i);
            } catch (Exception e) {
                manageStorageLauncher.launch(new Intent(Settings.ACTION_MANAGE_ALL_FILES_ACCESS_PERMISSION));
            }
        }
    }

    private void detectGpuAsync() {
        executor.execute(() -> {
            String renderer = queryGlRenderer();
            if (renderer == null) renderer = "N/D";
            String low = renderer.toLowerCase();
            String gpu = "Auto";
            if (low.contains("powervr") || low.contains("rogue") || low.contains("sgx")) gpu = "PowerVR";
            else if (low.contains("mali")) gpu = "Mali";
            else if (low.contains("adreno")) gpu = "Adreno";

            detectedGpu = gpu;
            detectedRenderer = renderer;
            mainHandler.post(this::updateGpuAndCacheStatus);
        });
    }

    private boolean hasGtaCache() {
        File gtaDir = new File(MozRpConfig.GTA_DIR);
        File texdb = new File(gtaDir, "texdb/gta3");
        File data = new File(gtaDir, "data");
        return texdb.isDirectory() && data.isDirectory();
    }

    private void updateGpuAndCacheStatus() {
        boolean cacheOk = hasGtaCache();
        String url = MozRpConfig.getCacheUrlForGpu(detectedGpu);
        String cacheMsg;
        if (cacheOk) {
            cacheMsg = "Cache 2.11: Pronto em /sdcard/GTA/";
        } else if (!url.isEmpty()) {
            cacheMsg = "Cache 2.11: Será baixado automaticamente (" + detectedGpu + ")";
        } else {
            cacheMsg = "Cache 2.11: Não encontrado (importe o .zip)";
        }
        tvGpuCacheStatus.setText("GPU: " + detectedGpu + " (" + detectedRenderer + ")\n" + cacheMsg);
    }

    private void queryServerStatus() {
        String[] parsed = parseServerAddress(false);
        final String host = parsed != null ? parsed[0] : MozRpConfig.SERVER_IP;
        final int port = parsed != null ? Integer.parseInt(parsed[1]) : MozRpConfig.SERVER_PORT;
        tvServerStatus.setText("Consultando " + host + ":" + port + "...");
        executor.execute(() -> {
            String status = fetchSampQuery(host, port);
            mainHandler.post(() -> tvServerStatus.setText(status));
        });
    }

    private String fetchSampQuery(String ip, int port) {
        try (DatagramSocket socket = new DatagramSocket()) {
            socket.setSoTimeout(2500);
            InetAddress addr = InetAddress.getByName(ip);
            String[] parts = addr.getHostAddress().split("\\.");
            byte[] req = new byte[11];
            req[0] = 'S'; req[1] = 'A'; req[2] = 'M'; req[3] = 'P';
            for (int i = 0; i < 4; i++) req[4 + i] = (byte) Integer.parseInt(parts[i]);
            req[8] = (byte) (port & 0xFF);
            req[9] = (byte) ((port >> 8) & 0xFF);
            req[10] = 'i';

            long t0 = System.currentTimeMillis();
            socket.send(new DatagramPacket(req, req.length, addr, port));
            byte[] buf = new byte[2048];
            DatagramPacket resp = new DatagramPacket(buf, buf.length);
            socket.receive(resp);
            long ping = System.currentTimeMillis() - t0;

            if (resp.getLength() < 16) return "OFFLINE";
            ByteBuffer bb = ByteBuffer.wrap(buf, 0, resp.getLength()).order(ByteOrder.LITTLE_ENDIAN);
            bb.position(11);
            bb.get(); // password
            int players = bb.getShort() & 0xFFFF;
            int maxPlayers = bb.getShort() & 0xFFFF;
            return "ONLINE • " + players + "/" + maxPlayers + " jogadores • " + ping + " ms";
        } catch (Exception e) {
            return "OFFLINE (ou sem internet)";
        }
    }

    private void onPlayClicked() {
        if (busy) return;
        if (!ensureStoragePermission()) return;

        String[] parsed = parseServerAddress(true);
        if (parsed == null) return;
        String host = parsed[0];
        int port = Integer.parseInt(parsed[1]);
        String normAddr = host + ":" + port;

        String nick = etNickname.getText().toString().trim();
        if (nick.length() < 3 || nick.length() > 24 || nick.contains(" ")) {
            Toast.makeText(this, "Digite um Nickname válido (3-24 caracteres, sem espaços).", Toast.LENGTH_SHORT).show();
            return;
        }

        getSharedPreferences(PREFS, MODE_PRIVATE).edit()
                .putString(KEY_NICK, nick)
                .putString(KEY_SERVER, normAddr)
                .apply();
        updateHeaderAddress(normAddr);
        writeSettingsIni(nick, host, port);

        int savedVer = getSharedPreferences(PREFS, MODE_PRIVATE).getInt(KEY_CACHE_VER, 0);
        String url = MozRpConfig.getCacheUrlForGpu(detectedGpu);
        if ((!hasGtaCache() || savedVer < MozRpConfig.CACHE_VERSION) && !url.isEmpty()) {
            downloadCacheAndLaunch(url);
        } else if (!hasGtaCache()) {
            Toast.makeText(this, "Cache não encontrado em /sdcard/GTA/. Importe o .zip primeiro.", Toast.LENGTH_LONG).show();
        } else {
            launchSampGame();
        }
    }

    private void writeSettingsIni(String nick, String host, int port) {
        try {
            File sampDir = new File(MozRpConfig.GTA_DIR, "SAMP");
            if (!sampDir.exists()) sampDir.mkdirs();
            File ini = new File(sampDir, "settings.ini");
            String content = "[client]\n"
                    + "name = " + nick + "\n"
                    + "host = " + host + "\n"
                    + "port = " + port + "\n\n"
                    + "[gui]\n"
                    + "Font = arial.ttf\n"
                    + "FontSize = 30.0\n"
                    + "FontOutline = 2\n";
            try (FileOutputStream fos = new FileOutputStream(ini)) {
                fos.write(content.getBytes(StandardCharsets.UTF_8));
            }
        } catch (Exception ignored) {
        }
    }

    private void downloadCacheAndLaunch(String urlStr) {
        setBusy(true, 0, "Conectando ao Cloudflare R2...");
        executor.execute(() -> {
            File tempZip = new File(getCacheDir(), "mozrp_cache.zip");
            try {
                HttpURLConnection conn = (HttpURLConnection) new URL(urlStr).openConnection();
                conn.setConnectTimeout(15000);
                conn.setReadTimeout(30000);
                conn.connect();
                if (conn.getResponseCode() < 200 || conn.getResponseCode() >= 300) {
                    throw new IllegalStateException("Erro HTTP " + conn.getResponseCode());
                }
                long total = conn.getContentLengthLong();
                long downloaded = 0;
                try (InputStream in = new BufferedInputStream(conn.getInputStream());
                     FileOutputStream out = new FileOutputStream(tempZip)) {
                    byte[] buf = new byte[16384];
                    int n;
                    while ((n = in.read(buf)) > 0) {
                        out.write(buf, 0, n);
                        downloaded += n;
                        if (total > 0) {
                            int pct = (int) ((downloaded * 80) / total);
                            setProgressUi(pct, "Baixando cache... " + pct + "%");
                        }
                    }
                } finally {
                    conn.disconnect();
                }

                setProgressUi(85, "Extraindo para /sdcard/GTA/...");
                try (InputStream fis = new FileInputStream(tempZip)) {
                    extractZipSafely(fis, new File(MozRpConfig.GTA_DIR));
                }
                tempZip.delete();
                getSharedPreferences(PREFS, MODE_PRIVATE).edit().putInt(KEY_CACHE_VER, MozRpConfig.CACHE_VERSION).apply();
                mainHandler.post(() -> {
                    setBusy(false, 100, "Concluído!");
                    updateGpuAndCacheStatus();
                    launchSampGame();
                });
            } catch (Exception e) {
                mainHandler.post(() -> {
                    setBusy(false, 0, "");
                    Toast.makeText(this, "Erro no download: " + e.getMessage(), Toast.LENGTH_LONG).show();
                });
            }
        });
    }

    private void importLocalZip(Uri uri) {
        setBusy(true, 10, "Importando .zip para /sdcard/GTA/...");
        executor.execute(() -> {
            try (InputStream is = getContentResolver().openInputStream(uri)) {
                if (is == null) throw new IllegalStateException("Arquivo inacessível");
                extractZipSafely(is, new File(MozRpConfig.GTA_DIR));
                getSharedPreferences(PREFS, MODE_PRIVATE).edit().putInt(KEY_CACHE_VER, MozRpConfig.CACHE_VERSION).apply();
                mainHandler.post(() -> {
                    setBusy(false, 100, "Importado!");
                    updateGpuAndCacheStatus();
                    Toast.makeText(this, "Cache importado com sucesso!", Toast.LENGTH_SHORT).show();
                });
            } catch (Exception e) {
                mainHandler.post(() -> {
                    setBusy(false, 0, "");
                    Toast.makeText(this, "Erro ao importar: " + e.getMessage(), Toast.LENGTH_LONG).show();
                });
            }
        });
    }

    private void extractZipSafely(InputStream is, File destDir) throws Exception {
        if (!destDir.exists()) destDir.mkdirs();
        String canonicalDest = destDir.getCanonicalPath();
        int count = 0;
        try (ZipInputStream zis = new ZipInputStream(new BufferedInputStream(is))) {
            ZipEntry entry;
            byte[] buf = new byte[16384];
            while ((entry = zis.getNextEntry()) != null) {
                File out = new File(destDir, entry.getName());
                if (!out.getCanonicalPath().startsWith(canonicalDest + File.separator)) {
                    throw new SecurityException("Entrada inválida: " + entry.getName());
                }
                if (entry.isDirectory()) {
                    out.mkdirs();
                } else {
                    File parent = out.getParentFile();
                    if (parent != null && !parent.exists()) parent.mkdirs();
                    try (FileOutputStream fos = new FileOutputStream(out)) {
                        int len;
                        while ((len = zis.read(buf)) > 0) fos.write(buf, 0, len);
                    }
                    count++;
                    if (count % 30 == 0) {
                        setProgressUi(60, "Extraindo... (" + count + " arquivos)");
                    }
                }
                zis.closeEntry();
            }
        }
    }

    private void setBusy(boolean isBusy, int pct, String msg) {
        busy = isBusy;
        btnPlay.setEnabled(!isBusy);
        btnImportZip.setEnabled(!isBusy);
        progressBar.setVisibility(isBusy ? View.VISIBLE : View.GONE);
        tvDownloadStatus.setVisibility(isBusy ? View.VISIBLE : View.GONE);
        progressBar.setProgress(pct);
        tvDownloadStatus.setText(msg);
    }

    private void setProgressUi(int pct, String msg) {
        mainHandler.post(() -> {
            progressBar.setProgress(pct);
            tvDownloadStatus.setText(msg);
        });
    }

    private void launchSampGame() {
        startActivity(new Intent(this, SAMP.class));
        finish();
    }

    private String queryGlRenderer() {
        try {
            EGLDisplay dpy = EGL14.eglGetDisplay(EGL14.EGL_DEFAULT_DISPLAY);
            if (dpy == EGL14.EGL_NO_DISPLAY) return null;
            int[] ver = new int[2];
            if (!EGL14.eglInitialize(dpy, ver, 0, ver, 1)) return null;
            int[] cfgAttribs = {
                    EGL14.EGL_RENDERABLE_TYPE, EGL14.EGL_OPENGL_ES2_BIT,
                    EGL14.EGL_SURFACE_TYPE, EGL14.EGL_PBUFFER_BIT,
                    EGL14.EGL_RED_SIZE, 8, EGL14.EGL_GREEN_SIZE, 8, EGL14.EGL_BLUE_SIZE, 8,
                    EGL14.EGL_NONE
            };
            EGLConfig[] configs = new EGLConfig[1];
            int[] num = new int[1];
            if (!EGL14.eglChooseConfig(dpy, cfgAttribs, 0, configs, 0, 1, num, 0) || num[0] == 0) {
                EGL14.eglTerminate(dpy);
                return null;
            }
            int[] ctxAttribs = {EGL14.EGL_CONTEXT_CLIENT_VERSION, 2, EGL14.EGL_NONE};
            EGLContext ctx = EGL14.eglCreateContext(dpy, configs[0], EGL14.EGL_NO_CONTEXT, ctxAttribs, 0);
            int[] surfAttribs = {EGL14.EGL_WIDTH, 1, EGL14.EGL_HEIGHT, 1, EGL14.EGL_NONE};
            EGLSurface surf = EGL14.eglCreatePbufferSurface(dpy, configs[0], surfAttribs, 0);
            EGL14.eglMakeCurrent(dpy, surf, surf, ctx);
            String r = GLES20.glGetString(GLES20.GL_RENDERER);
            EGL14.eglMakeCurrent(dpy, EGL14.EGL_NO_SURFACE, EGL14.EGL_NO_SURFACE, EGL14.EGL_NO_CONTEXT);
            EGL14.eglDestroySurface(dpy, surf);
            EGL14.eglDestroyContext(dpy, ctx);
            EGL14.eglTerminate(dpy);
            return r;
        } catch (Exception e) {
            return null;
        }
    }

    @Override
    protected void onSaveInstanceState(Bundle outState) {
        super.onSaveInstanceState(outState);
        if (etServerAddress != null) {
            outState.putString("draft_server", etServerAddress.getText().toString());
        }
        if (etNickname != null) {
            outState.putString("draft_nick", etNickname.getText().toString());
        }
    }

    private void setFullScreenMode() {
        try {
            getWindow().setSoftInputMode(WindowManager.LayoutParams.SOFT_INPUT_ADJUST_RESIZE
                    | WindowManager.LayoutParams.SOFT_INPUT_STATE_HIDDEN);
            getWindow().addFlags(WindowManager.LayoutParams.FLAG_DRAWS_SYSTEM_BAR_BACKGROUNDS);
            getWindow().setStatusBarColor(Color.parseColor("#0E1117"));
            getWindow().setNavigationBarColor(Color.parseColor("#0E1117"));
            if (getSupportActionBar() != null) getSupportActionBar().hide();
        } catch (Exception ignored) {
        }
    }
}
