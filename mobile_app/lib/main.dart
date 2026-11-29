// ignore: deprecated_member_use
import 'package:flutter/material.dart';

import 'api_client.dart';
import 'screens/admin_screens.dart';
import 'screens/admin_management_screen.dart';
import 'screens/student_report_screen.dart';
import 'screens/teacher_screens.dart';

Future<void> main() async {
  WidgetsFlutterBinding.ensureInitialized();
  final api = MobileApi();
  runApp(GestionNotesApp(api: api));
}

class GestionNotesApp extends StatefulWidget {
  const GestionNotesApp({super.key, required this.api});

  final MobileApi api;

  @override
  State<GestionNotesApp> createState() => _GestionNotesAppState();
}

class _GestionNotesAppState extends State<GestionNotesApp> {
  Map<String, dynamic>? _user;
  Object? _restoreError;
  bool _restoring = true;

  @override
  void initState() {
    super.initState();
    _restoreSession();
  }

  Future<void> _restoreSession() async {
    try {
      await widget.api.restoreToken();
      if (widget.api.isAuthenticated) {
        _user = await widget.api.getUser();
      }
      _restoreError = null;
    } on ApiException catch (error) {
      if (error.statusCode != 401) {
        _restoreError = error;
      } else {
        await widget.api.logout();
      }
    } catch (error) {
      _restoreError = error;
    } finally {
      if (mounted) {
        setState(() => _restoring = false);
      }
    }
  }

  void _onLogin(Map<String, dynamic> user) {
    setState(() {
      _user = user;
      _restoreError = null;
    });
  }

  Future<void> _onLogout() async {
    await widget.api.logout();
    if (mounted) {
      setState(() => _user = null);
    }
  }

  @override
  Widget build(BuildContext context) {
    return MaterialApp(
      title: 'Gestion des notes',
      debugShowCheckedModeBanner: false,
      theme: ThemeData(
        useMaterial3: true,
        colorScheme:
            ColorScheme.fromSeed(
              seedColor: const Color(0xFF5146B8),
              surface: Colors.white,
            ).copyWith(
              primary: const Color(0xFF5146B8),
              secondary: const Color(0xFF07877C),
              surface: Colors.white,
              onSurface: const Color(0xFF202238),
            ),
        scaffoldBackgroundColor: const Color(0xFFF5F6FB),
        appBarTheme: const AppBarTheme(
          backgroundColor: Colors.white,
          foregroundColor: Color(0xFF202238),
          surfaceTintColor: Colors.transparent,
          elevation: 0,
          scrolledUnderElevation: 0,
          titleTextStyle: TextStyle(
            color: Color(0xFF202238),
            fontSize: 18,
            fontWeight: FontWeight.w800,
          ),
          shape: Border(bottom: BorderSide(color: Color(0xFFE9EAF1))),
        ),
        cardTheme: CardThemeData(
          color: Colors.white,
          elevation: 1,
          shadowColor: Color(0x140E1B4D),
          margin: EdgeInsets.zero,
          shape: RoundedRectangleBorder(
            borderRadius: BorderRadius.circular(22),
            side: const BorderSide(color: Color(0xFFE9EAF1)),
          ),
        ),
        inputDecorationTheme: InputDecorationTheme(
          filled: true,
          fillColor: Color(0xFFFCFCFE),
          contentPadding: const EdgeInsets.symmetric(
            horizontal: 16,
            vertical: 17,
          ),
          border: OutlineInputBorder(
            borderRadius: BorderRadius.circular(16),
            borderSide: const BorderSide(color: Color(0xFFE0E2EC)),
          ),
          enabledBorder: OutlineInputBorder(
            borderRadius: BorderRadius.circular(16),
            borderSide: const BorderSide(color: Color(0xFFE0E2EC)),
          ),
          focusedBorder: OutlineInputBorder(
            borderRadius: BorderRadius.circular(16),
            borderSide: const BorderSide(color: Color(0xFF5146B8), width: 1.7),
          ),
        ),
        filledButtonTheme: FilledButtonThemeData(
          style: FilledButton.styleFrom(
            minimumSize: const Size.fromHeight(54),
            shape: RoundedRectangleBorder(
              borderRadius: BorderRadius.circular(16),
            ),
            textStyle: const TextStyle(fontWeight: FontWeight.w700),
          ),
        ),
        outlinedButtonTheme: OutlinedButtonThemeData(
          style: OutlinedButton.styleFrom(
            minimumSize: const Size.fromHeight(52),
            shape: RoundedRectangleBorder(
              borderRadius: BorderRadius.circular(16),
            ),
          ),
        ),
        navigationBarTheme: NavigationBarThemeData(
          backgroundColor: Colors.white,
          indicatorColor: const Color(0xFFE9E6FF),
          elevation: 0,
          height: 72,
        ),
        snackBarTheme: SnackBarThemeData(
          behavior: SnackBarBehavior.floating,
          backgroundColor: const Color(0xFF292A3B),
          shape: RoundedRectangleBorder(
            borderRadius: BorderRadius.circular(14),
          ),
        ),
      ),
      home: _restoring
          ? const _ChargementInitial()
          : _restoreError != null
          ? _ErreurInitiale(
              error: _restoreError!,
              onRetry: () {
                setState(() {
                  _restoring = true;
                  _restoreError = null;
                });
                _restoreSession();
              },
            )
          : _user == null
          ? LoginScreen(api: widget.api, onLogin: _onLogin)
          : RoleShell(api: widget.api, user: _user!, onLogout: _onLogout),
    );
  }
}

class _ChargementInitial extends StatelessWidget {
  const _ChargementInitial();

  @override
  Widget build(BuildContext context) {
    return const Scaffold(body: Center(child: CircularProgressIndicator()));
  }
}

class _ErreurInitiale extends StatelessWidget {
  const _ErreurInitiale({required this.error, required this.onRetry});

  final Object error;
  final VoidCallback onRetry;

  @override
  Widget build(BuildContext context) {
    return Scaffold(
      body: Center(
        child: Padding(
          padding: const EdgeInsets.all(24),
          child: Column(
            mainAxisSize: MainAxisSize.min,
            children: [
              const Icon(Icons.cloud_off_outlined, size: 44),
              const SizedBox(height: 12),
              Text('$error', textAlign: TextAlign.center),
              const SizedBox(height: 16),
              FilledButton(onPressed: onRetry, child: const Text('Réessayer')),
            ],
          ),
        ),
      ),
    );
  }
}

class LoginScreen extends StatefulWidget {
  const LoginScreen({super.key, required this.api, required this.onLogin});

  final MobileApi api;
  final ValueChanged<Map<String, dynamic>> onLogin;

  @override
  State<LoginScreen> createState() => _LoginScreenState();
}

class _LoginScreenState extends State<LoginScreen> {
  final _formKey = GlobalKey<FormState>();
  final _username = TextEditingController();
  final _password = TextEditingController();
  bool _busy = false;
  String? _error;

  @override
  void dispose() {
    _username.dispose();
    _password.dispose();
    super.dispose();
  }

  Future<void> _submit() async {
    if (!_formKey.currentState!.validate()) return;
    setState(() {
      _busy = true;
      _error = null;
    });
    try {
      final user = await widget.api.login(
        _username.text.trim(),
        _password.text,
      );
      widget.onLogin(user);
    } on ApiException catch (error) {
      setState(() => _error = error.message);
    } finally {
      if (mounted) setState(() => _busy = false);
    }
  }

  @override
  Widget build(BuildContext context) {
    return Scaffold(
      body: SafeArea(
        child: Center(
          child: SingleChildScrollView(
            padding: const EdgeInsets.all(24),
            child: ConstrainedBox(
              constraints: const BoxConstraints(maxWidth: 440),
              child: Card(
                child: Padding(
                  padding: const EdgeInsets.all(26),
                  child: Form(
                    key: _formKey,
                    child: Column(
                      crossAxisAlignment: CrossAxisAlignment.stretch,
                      children: [
                        Row(
                          children: [
                            Container(
                              width: 54,
                              height: 54,
                              decoration: BoxDecoration(
                                gradient: const LinearGradient(
                                  colors: [
                                    Color(0xFF5146B8),
                                    Color(0xFF756AE3),
                                  ],
                                  begin: Alignment.topLeft,
                                  end: Alignment.bottomRight,
                                ),
                                borderRadius: BorderRadius.circular(18),
                                boxShadow: [
                                  BoxShadow(
                                    color: const Color(0xFF5146B8)
                                        .withValues(alpha: .22),
                                    blurRadius: 16,
                                    offset: const Offset(0, 7),
                                  ),
                                ],
                              ),
                              child: const Icon(
                                Icons.school_rounded,
                                color: Colors.white,
                                size: 28,
                              ),
                            ),
                            const SizedBox(width: 12),
                            const Expanded(
                              child: Column(
                                crossAxisAlignment: CrossAxisAlignment.start,
                                children: [
                                  Text(
                                    'GESTION SCOLAIRE',
                                    style: TextStyle(
                                      color: Color(0xFF5146B8),
                                      fontSize: 11,
                                      letterSpacing: 1.15,
                                      fontWeight: FontWeight.w800,
                                    ),
                                  ),
                                  SizedBox(height: 3),
                                  Text(
                                    'Gestion des notes',
                                    style: TextStyle(
                                      fontSize: 16,
                                      fontWeight: FontWeight.w700,
                                    ),
                                  ),
                                ],
                              ),
                            ),
                          ],
                        ),
                        const SizedBox(height: 30),
                        Text(
                          'Bienvenue',
                          style: TextStyle(
                            color: Theme.of(context).colorScheme.primary,
                            fontWeight: FontWeight.w700,
                          ),
                        ),
                        const SizedBox(height: 4),
                        Text(
                          'Connexion',
                          style: Theme.of(context).textTheme.headlineMedium
                              ?.copyWith(fontWeight: FontWeight.w800),
                        ),
                        const SizedBox(height: 8),
                        const Text('Accédez à votre espace personnel.'),
                        const SizedBox(height: 24),
                        if (_error != null) ...[
                          _ErreurBanniere(_error!),
                          const SizedBox(height: 16),
                        ],
                        TextFormField(
                          controller: _username,
                          textInputAction: TextInputAction.next,
                          autofillHints: const [AutofillHints.username],
                          decoration: const InputDecoration(
                            labelText: 'Identifiant ou matricule',
                            prefixIcon: Icon(Icons.person_outline),
                          ),
                          validator: (value) => value == null || value.isEmpty
                              ? 'Saisissez votre identifiant.'
                              : null,
                        ),
                        const SizedBox(height: 14),
                        TextFormField(
                          controller: _password,
                          obscureText: true,
                          onFieldSubmitted: (_) => _submit(),
                          autofillHints: const [AutofillHints.password],
                          decoration: const InputDecoration(
                            labelText: 'Mot de passe',
                            prefixIcon: Icon(Icons.lock_outline),
                          ),
                          validator: (value) => value == null || value.isEmpty
                              ? 'Saisissez votre mot de passe.'
                              : null,
                        ),
                        const SizedBox(height: 20),
                        FilledButton.icon(
                          onPressed: _busy ? null : _submit,
                          icon: _busy
                              ? const SizedBox(
                                  width: 18,
                                  height: 18,
                                  child: CircularProgressIndicator(
                                    strokeWidth: 2,
                                  ),
                                )
                              : const Icon(Icons.login),
                          label: const Text('Se connecter'),
                        ),
                      ],
                    ),
                  ),
                ),
              ),
            ),
          ),
        ),
      ),
    );
  }
}

class RoleShell extends StatefulWidget {
  const RoleShell({
    super.key,
    required this.api,
    required this.user,
    required this.onLogout,
  });

  final MobileApi api;
  final Map<String, dynamic> user;
  final Future<void> Function() onLogout;

  @override
  State<RoleShell> createState() => _RoleShellState();
}

class _RoleShellState extends State<RoleShell> {
  int _adminTab = 0;

  @override
  Widget build(BuildContext context) {
    final role = widget.user['role'] as String? ?? '';
    final isAdmin = role == 'admin';
    final title = switch (role) {
      'etudiant' => 'Espace étudiant',
      'enseignant' => 'Espace enseignant',
      'admin' => 'Administration',
      _ => 'Gestion des notes',
    };

    Widget body;
    if (role == 'etudiant') {
      body = StudentReportScreen(api: widget.api);
    } else if (role == 'enseignant') {
      body = TeacherEvaluationsScreen(api: widget.api);
    } else if (isAdmin) {
      body = switch (_adminTab) {
        0 => AdminEvaluationsScreen(api: widget.api),
        1 => AdminManagementScreen(api: widget.api),
        _ => AdminJournalScreen(api: widget.api),
      };
    } else {
      body = const Center(child: Text('Rôle utilisateur non reconnu.'));
    }

    return Scaffold(
      appBar: AppBar(
        toolbarHeight: 76,
        leadingWidth: 62,
        leading: Padding(
          padding: const EdgeInsets.only(left: 14),
          child: CircleAvatar(
            backgroundColor: Theme.of(context).colorScheme.primaryContainer,
            child: Icon(switch (role) {
              'etudiant' => Icons.school_rounded,
              'enseignant' => Icons.auto_stories_rounded,
              'admin' => Icons.admin_panel_settings_rounded,
              _ => Icons.account_circle_outlined,
            }, color: Theme.of(context).colorScheme.primary),
          ),
        ),
        title: Column(
          crossAxisAlignment: CrossAxisAlignment.start,
          children: [
            Text(
              title,
              style: const TextStyle(fontSize: 16, fontWeight: FontWeight.w800),
            ),
            Text(
              '${widget.user['name'] ?? ''}',
              maxLines: 1,
              overflow: TextOverflow.ellipsis,
              style: Theme.of(context).textTheme.labelMedium
                  ?.copyWith(color: Colors.blueGrey.shade600),
            ),
          ],
        ),
        actions: [
          IconButton(
            tooltip: 'Se déconnecter',
            onPressed: widget.onLogout,
            icon: const Icon(Icons.logout),
            style: IconButton.styleFrom(
              backgroundColor: Colors.white,
              foregroundColor: Theme.of(context).colorScheme.primary,
            ),
          ),
          const SizedBox(width: 6),
        ],
      ),
      body: body,
      bottomNavigationBar: isAdmin
          ? NavigationBar(
              selectedIndex: _adminTab,
              onDestinationSelected: (index) =>
                  setState(() => _adminTab = index),
              destinations: const [
                NavigationDestination(
                  icon: Icon(Icons.fact_check_outlined),
                  selectedIcon: Icon(Icons.fact_check),
                  label: 'Validations',
                ),
                NavigationDestination(
                  icon: Icon(Icons.storage_outlined),
                  selectedIcon: Icon(Icons.storage),
                  label: 'Données',
                ),
                NavigationDestination(
                  icon: Icon(Icons.history),
                  label: 'Journal',
                ),
              ],
            )
          : null,
    );
  }
}

class _ErreurBanniere extends StatelessWidget {
  const _ErreurBanniere(this.message);

  final String message;

  @override
  Widget build(BuildContext context) {
    return Container(
      padding: const EdgeInsets.all(12),
      decoration: BoxDecoration(
        color: const Color(0xFFFFE4E6),
        borderRadius: BorderRadius.circular(12),
      ),
      child: Text(message, style: const TextStyle(color: Color(0xFF9F1239))),
    );
  }
}
