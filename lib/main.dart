import 'package:flutter/material.dart';
import 'package:flutter/services.dart';

// =========================================================
// CONFIGURAÇÃO DO LAUNCHER MOZ RP — EDITE AQUI
// =========================================================
const String kServerName = 'Moçambique Roleplay [Moz RP]';
const String kServerIp = '188.165.192.24:5740'; // IP público do servidor Moz RP
const String kWebsiteUrl = 'https://site-mozrp.vercel.app';
const String kDiscordUrl = 'https://site-mozrp.vercel.app/#comunidade';
const String kWhatsappUrl = 'https://site-mozrp.vercel.app/#comunidade';

void main() {
  runApp(const MozRpLauncherApp());
}

class MozRpLauncherApp extends StatelessWidget {
  const MozRpLauncherApp({super.key});

  @override
  Widget build(BuildContext context) {
    return MaterialApp(
      title: 'Moz RP Launcher',
      debugShowCheckedModeBanner: false,
      theme: ThemeData.dark().copyWith(
        scaffoldBackgroundColor: const Color(0xFF0C0E11),
        colorScheme: const ColorScheme.dark(
          primary: Color(0xFFE5A93C),
          secondary: Color(0xFF1E9E5A),
          surface: Color(0xFF161A21),
        ),
      ),
      home: const LauncherHomePage(),
    );
  }
}

class LauncherHomePage extends StatefulWidget {
  const LauncherHomePage({super.key});

  @override
  State<LauncherHomePage> createState() => _LauncherHomePageState();
}

class _LauncherHomePageState extends State<LauncherHomePage> {
  static const _channel = MethodChannel('mozrp/launcher');
  final _nickController = TextEditingController(text: 'nobody_br');
  bool _clientInstalled = false;
  bool _checking = true;

  @override
  void initState() {
    super.initState();
    _checkClient();
  }

  Future<void> _checkClient() async {
    setState(() => _checking = true);
    try {
      final bool installed = await _channel.invokeMethod('isClientInstalled');
      if (mounted) {
        setState(() {
          _clientInstalled = installed;
          _checking = false;
        });
      }
    } catch (_) {
      if (mounted) setState(() => _checking = false);
    }
  }

  Future<void> _launchGame() async {
    await Clipboard.setData(const ClipboardData(text: kServerIp));
    try {
      final bool ok = await _channel.invokeMethod('launchGame');
      if (!ok && mounted) {
        _showSnack('Cliente SA-MP não encontrado. Baixe pelo portal primeiro.');
      }
    } catch (e) {
      if (mounted) _showSnack('Erro ao abrir o jogo: $e');
    }
  }

  Future<void> _openUrl(String url) async {
    try {
      await _channel.invokeMethod('openUrl', {'url': url});
    } catch (_) {
      if (mounted) _showSnack('Não foi possível abrir o link.');
    }
  }

  void _copyIp() {
    Clipboard.setData(const ClipboardData(text: kServerIp));
    _showSnack('IP copiado: $kServerIp');
  }

  void _showSnack(String msg) {
    ScaffoldMessenger.of(context).showSnackBar(
      SnackBar(
        content: Text(msg),
        backgroundColor: const Color(0xFF1C212B),
        behavior: SnackBarBehavior.floating,
      ),
    );
  }

  @override
  void dispose() {
    _nickController.dispose();
    super.dispose();
  }

  @override
  Widget build(BuildContext context) {
    return Scaffold(
      appBar: AppBar(
        backgroundColor: const Color(0xFF111419),
        elevation: 0,
        title: Row(
          children: [
            Column(
              mainAxisSize: MainAxisSize.min,
              children: [
                Container(width: 14, height: 5, color: const Color(0xFF1E9E5A)),
                Container(width: 14, height: 5, color: const Color(0xFFE5A93C)),
                Container(width: 14, height: 5, color: const Color(0xFFD63D3D)),
              ],
            ),
            const SizedBox(width: 10),
            const Text(
              'MOZ RP LAUNCHER',
              style: TextStyle(fontWeight: FontWeight.w700, fontSize: 16, letterSpacing: 1),
            ),
          ],
        ),
        actions: [
          IconButton(
            onPressed: _checkClient,
            icon: const Icon(Icons.refresh),
            tooltip: 'Verificar cliente',
          ),
        ],
      ),
      body: ListView(
        padding: const EdgeInsets.all(20),
        children: [
          // Server card
          Container(
            padding: const EdgeInsets.all(18),
            decoration: BoxDecoration(
              color: const Color(0xFF161A21),
              borderRadius: BorderRadius.circular(10),
              border: Border.all(color: const Color(0xFF262C38)),
            ),
            child: Column(
              crossAxisAlignment: CrossAxisAlignment.start,
              children: [
                Row(
                  mainAxisAlignment: MainAxisAlignment.spaceBetween,
                  children: [
                    const Text(
                      kServerName,
                      style: TextStyle(fontSize: 16, fontWeight: FontWeight.w700),
                    ),
                    Container(
                      padding: const EdgeInsets.symmetric(horizontal: 10, vertical: 3),
                      decoration: BoxDecoration(
                        color: const Color(0xFF1E9E5A).withValues(alpha: 0.16),
                        borderRadius: BorderRadius.circular(20),
                        border: Border.all(color: const Color(0xFF1E9E5A)),
                      ),
                      child: const Text(
                        'ONLINE',
                        style: TextStyle(fontSize: 11, fontWeight: FontWeight.w700, color: Color(0xFF5EE39A)),
                      ),
                    ),
                  ],
                ),
                const SizedBox(height: 12),
                Row(
                  children: [
                    Expanded(
                      child: Text(
                        kServerIp,
                        style: const TextStyle(
                          fontFamily: 'monospace',
                          fontSize: 15,
                          color: Color(0xFFE5A93C),
                          fontWeight: FontWeight.w600,
                        ),
                      ),
                    ),
                    TextButton.icon(
                      onPressed: _copyIp,
                      icon: const Icon(Icons.copy, size: 16),
                      label: const Text('Copiar IP'),
                    ),
                  ],
                ),
                const Divider(color: Color(0xFF262C38)),
                const SizedBox(height: 6),
                Row(
                  children: [
                    Icon(
                      _clientInstalled ? Icons.check_circle : Icons.warning_amber_rounded,
                      size: 18,
                      color: _clientInstalled ? const Color(0xFF1E9E5A) : const Color(0xFFE5A93C),
                    ),
                    const SizedBox(width: 8),
                    Expanded(
                      child: Text(
                        _checking
                            ? 'Verificando cliente SA-MP...'
                            : _clientInstalled
                                ? 'Cliente SA-MP pronto para jogar'
                                : 'Cliente SA-MP não instalado neste aparelho',
                        style: const TextStyle(color: Color(0xFF9AA3B2), fontSize: 13),
                      ),
                    ),
                  ],
                ),
              ],
            ),
          ),

          const SizedBox(height: 18),

          // Nick input
          TextField(
            controller: _nickController,
            decoration: InputDecoration(
              labelText: 'Seu Nick no Servidor',
              hintText: 'Ex: Nome_Sobrenome',
              filled: true,
              fillColor: const Color(0xFF161A21),
              border: OutlineInputBorder(
                borderRadius: BorderRadius.circular(8),
                borderSide: const BorderSide(color: Color(0xFF262C38)),
              ),
              enabledBorder: OutlineInputBorder(
                borderRadius: BorderRadius.circular(8),
                borderSide: const BorderSide(color: Color(0xFF262C38)),
              ),
            ),
          ),

          const SizedBox(height: 18),

          // Play button
          SizedBox(
            height: 54,
            child: ElevatedButton.icon(
              onPressed: _clientInstalled ? _launchGame : () => _openUrl(kWebsiteUrl),
              style: ElevatedButton.styleFrom(
                backgroundColor: _clientInstalled ? const Color(0xFF1E9E5A) : const Color(0xFFE5A93C),
                foregroundColor: _clientInstalled ? Colors.white : Colors.black,
                shape: RoundedRectangleBorder(borderRadius: BorderRadius.circular(8)),
              ),
              icon: Icon(_clientInstalled ? Icons.play_arrow_rounded : Icons.download_rounded, size: 26),
              label: Text(
                _clientInstalled ? 'JOGAR MOZ RP' : 'BAIXAR CLIENTE NO PORTAL',
                style: const TextStyle(fontSize: 16, fontWeight: FontWeight.w700, letterSpacing: 0.6),
              ),
            ),
          ),

          const SizedBox(height: 24),
          const Text(
            'ACESSO RÁPIDO',
            style: TextStyle(fontSize: 12, color: Color(0xFF9AA3B2), letterSpacing: 1, fontWeight: FontWeight.w600),
          ),
          const SizedBox(height: 10),

          Row(
            children: [
              Expanded(
                child: OutlinedButton(
                  onPressed: () => _openUrl(kWebsiteUrl),
                  style: OutlinedButton.styleFrom(
                    padding: const EdgeInsets.symmetric(vertical: 14),
                    side: const BorderSide(color: Color(0xFF262C38)),
                  ),
                  child: const Text('Portal & Blog'),
                ),
              ),
              const SizedBox(width: 10),
              Expanded(
                child: OutlinedButton(
                  onPressed: () => _openUrl(kDiscordUrl),
                  style: OutlinedButton.styleFrom(
                    padding: const EdgeInsets.symmetric(vertical: 14),
                    side: const BorderSide(color: Color(0xFF262C38)),
                  ),
                  child: const Text('Discord'),
                ),
              ),
              const SizedBox(width: 10),
              Expanded(
                child: OutlinedButton(
                  onPressed: () => _openUrl(kWhatsappUrl),
                  style: OutlinedButton.styleFrom(
                    padding: const EdgeInsets.symmetric(vertical: 14),
                    side: const BorderSide(color: Color(0xFF262C38)),
                  ),
                  child: const Text('WhatsApp'),
                ),
              ),
            ],
          ),
        ],
      ),
    );
  }
}
