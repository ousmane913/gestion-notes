// ignore: deprecated_member_use
import 'package:flutter/material.dart';

import '../api_client.dart';

class TeacherEvaluationsScreen extends StatefulWidget {
  const TeacherEvaluationsScreen({super.key, required this.api});

  final MobileApi api;

  @override
  State<TeacherEvaluationsScreen> createState() =>
      _TeacherEvaluationsScreenState();
}

class _TeacherEvaluationsScreenState extends State<TeacherEvaluationsScreen> {
  late Future<Map<String, dynamic>> _evaluations;

  @override
  void initState() {
    super.initState();
    _evaluations = widget.api.get('teacher/evaluations/');
  }

  Future<void> _reload() async {
    setState(() => _evaluations = widget.api.get('teacher/evaluations/'));
    await _evaluations;
  }

  Future<void> _create() async {
    final evaluationId = await Navigator.of(context).push<int>(
      MaterialPageRoute(
        builder: (_) => CreateEvaluationScreen(api: widget.api),
      ),
    );
    if (evaluationId == null || !mounted) return;
    await _openEvaluation(evaluationId);
    if (mounted) await _reload();
  }

  Future<void> _open(Map<String, dynamic> evaluation) async {
    final updated = await _openEvaluation(evaluation['id'] as int);
    if (updated == true) _reload();
  }

  Future<bool?> _openEvaluation(int evaluationId) {
    return Navigator.of(context).push<bool>(
      MaterialPageRoute(
        builder: (_) => TeacherEvaluationScreen(
          api: widget.api,
          evaluationId: evaluationId,
        ),
      ),
    );
  }

  @override
  Widget build(BuildContext context) {
    return Scaffold(
      floatingActionButton: FloatingActionButton.extended(
        onPressed: _create,
        icon: const Icon(Icons.add),
        label: const Text('Nouvelle évaluation'),
      ),
      body: FutureBuilder<Map<String, dynamic>>(
        future: _evaluations,
        builder: (context, snapshot) {
          if (snapshot.hasError) {
            return _ErreurListe(message: '${snapshot.error}', onRetry: _reload);
          }
          if (!snapshot.hasData) {
            return const Center(child: CircularProgressIndicator());
          }
          final evaluations = (snapshot.data!['evaluations'] as List<dynamic>)
              .cast<Map<String, dynamic>>();
          return RefreshIndicator(
            onRefresh: _reload,
            child: ListView(
              physics: const AlwaysScrollableScrollPhysics(),
              padding: const EdgeInsets.fromLTRB(16, 8, 16, 96),
              children: [
                Card(
                  color: const Color(0xFFEDEBFF),
                  child: Padding(
                    padding: const EdgeInsets.all(18),
                    child: Row(
                      children: [
                        Expanded(
                          child: Column(
                            crossAxisAlignment: CrossAxisAlignment.start,
                            children: [
                              Text(
                                'MON ESPACE',
                                style: TextStyle(
                                  color: Theme.of(context).colorScheme.primary,
                                  fontSize: 11,
                                  letterSpacing: 1.1,
                                  fontWeight: FontWeight.w800,
                                ),
                              ),
                              const SizedBox(height: 5),
                              Text(
                                'Mes évaluations',
                                style: Theme.of(context).textTheme.titleLarge
                                    ?.copyWith(fontWeight: FontWeight.w800),
                              ),
                              const SizedBox(height: 3),
                              Text(
                                'Créez une évaluation et saisissez les notes.',
                                style: TextStyle(
                                  color: Colors.blueGrey.shade700,
                                  fontSize: 13,
                                ),
                              ),
                            ],
                          ),
                        ),
                        const SizedBox(width: 10),
                        Icon(
                          Icons.assignment_turned_in_rounded,
                          size: 34,
                          color: Theme.of(context).colorScheme.primary,
                        ),
                      ],
                    ),
                  ),
                ),
                const SizedBox(height: 16),
                if (evaluations.isEmpty)
                  const _CarteInfo('Aucune évaluation pour le moment.')
                else
                  ...evaluations.map(
                    (evaluation) => _EvaluationTile(
                      evaluation: evaluation,
                      onTap: () => _open(evaluation),
                    ),
                  ),
              ],
            ),
          );
        },
      ),
    );
  }
}

class _EvaluationTile extends StatelessWidget {
  const _EvaluationTile({required this.evaluation, required this.onTap});

  final Map<String, dynamic> evaluation;
  final VoidCallback onTap;

  @override
  Widget build(BuildContext context) {
    final status = evaluation['status'] as String;
    return Card(
      margin: const EdgeInsets.only(bottom: 10),
      child: ListTile(
        onTap: onTap,
        leading: CircleAvatar(
          backgroundColor: Theme.of(context).colorScheme.primaryContainer,
          child: Icon(
            Icons.assignment_outlined,
            color: Theme.of(context).colorScheme.primary,
          ),
        ),
        contentPadding: const EdgeInsets.symmetric(horizontal: 16, vertical: 8),
        title: Text(
          evaluation['subject'] as String,
          style: const TextStyle(fontWeight: FontWeight.w700),
        ),
        subtitle: Padding(
          padding: const EdgeInsets.only(top: 5),
          child: Text(
            '${evaluation['classroom']} · ${evaluation['type']} · ${evaluation['date']}',
          ),
        ),
        trailing: Column(
          mainAxisAlignment: MainAxisAlignment.center,
          crossAxisAlignment: CrossAxisAlignment.end,
          children: [
            _StatutChip(
              label: evaluation['status_label'] as String,
              status: status,
            ),
            const SizedBox(height: 5),
            const Icon(Icons.chevron_right, size: 20),
          ],
        ),
      ),
    );
  }
}

class CreateEvaluationScreen extends StatefulWidget {
  const CreateEvaluationScreen({super.key, required this.api});

  final MobileApi api;

  @override
  State<CreateEvaluationScreen> createState() => _CreateEvaluationScreenState();
}

class _CreateEvaluationScreenState extends State<CreateEvaluationScreen> {
  final _formKey = GlobalKey<FormState>();
  final _coefficient = TextEditingController(text: '1');
  late Future<Map<String, dynamic>> _options;
  int? _subjectId;
  int? _typeId;
  DateTime _date = DateTime.now();
  String _bareme = '20';
  bool _busy = false;

  @override
  void initState() {
    super.initState();
    _options = widget.api.get('teacher/options/');
  }

  @override
  void dispose() {
    _coefficient.dispose();
    super.dispose();
  }

  Future<void> _pickDate() async {
    final date = await showDatePicker(
      context: context,
      initialDate: _date,
      firstDate: DateTime(2000),
      lastDate: DateTime(2100),
      helpText: 'Date de l’évaluation',
    );
    if (date != null) setState(() => _date = date);
  }

  Future<void> _retryOptions() async {
    setState(() => _options = widget.api.get('teacher/options/'));
    await _options;
  }

  Future<void> _submit() async {
    if (!_formKey.currentState!.validate() ||
        _subjectId == null ||
        _typeId == null) {
      return;
    }
    setState(() => _busy = true);
    try {
      final response = await widget.api.post('teacher/evaluations/', {
        'subject_id': _subjectId,
        'type_id': _typeId,
        'date': _date.toIso8601String().substring(0, 10),
        'bareme': _bareme,
        'coefficient': _coefficient.text.trim().replaceAll(',', '.'),
      });
      final evaluation = response['evaluation'];
      if (evaluation is! Map<String, dynamic> || evaluation['id'] is! int) {
        throw const ApiException(
          'L’évaluation a été créée, mais la réponse du serveur est invalide.',
        );
      }
      if (mounted) Navigator.of(context).pop(evaluation['id'] as int);
    } on ApiException catch (error) {
      if (mounted) _message(context, error.message);
    } finally {
      if (mounted) setState(() => _busy = false);
    }
  }

  @override
  Widget build(BuildContext context) {
    return Scaffold(
      appBar: AppBar(title: const Text('Nouvelle évaluation')),
      body: FutureBuilder<Map<String, dynamic>>(
        future: _options,
        builder: (context, snapshot) {
          if (snapshot.hasError) {
            return _ErreurListe(
              message: '${snapshot.error}',
              onRetry: _retryOptions,
            );
          }
          if (!snapshot.hasData) {
            return const Center(child: CircularProgressIndicator());
          }
          final subjects = (snapshot.data!['subjects'] as List<dynamic>)
              .cast<Map<String, dynamic>>();
          final types = (snapshot.data!['evaluation_types'] as List<dynamic>)
              .cast<Map<String, dynamic>>();
          if (subjects.isEmpty || types.isEmpty) {
            return const _CarteInfo(
              'Aucune matière affectée ou aucun type d’évaluation disponible.',
            );
          }
          _subjectId ??= subjects.first['id'] as int;
          _typeId ??= types.first['id'] as int;
          return Form(
            key: _formKey,
            child: ListView(
              padding: const EdgeInsets.all(16),
              children: [
                DropdownButtonFormField<int>(
                  isExpanded: true,
                  initialValue: _subjectId,
                  decoration: const InputDecoration(
                    labelText: 'Matière',
                    prefixIcon: Icon(Icons.menu_book_outlined),
                  ),
                  items: subjects
                      .map(
                        (subject) => DropdownMenuItem<int>(
                          value: subject['id'] as int,
                          child: Text(
                            subject['label'] as String,
                            maxLines: 1,
                            overflow: TextOverflow.ellipsis,
                          ),
                        ),
                      )
                      .toList(),
                  onChanged: (value) => setState(() => _subjectId = value),
                ),
                const SizedBox(height: 14),
                DropdownButtonFormField<int>(
                  initialValue: _typeId,
                  decoration: const InputDecoration(
                    labelText: 'Type d’évaluation',
                    prefixIcon: Icon(Icons.assignment_outlined),
                  ),
                  items: types
                      .map(
                        (type) => DropdownMenuItem<int>(
                          value: type['id'] as int,
                          child: Text(type['label'] as String),
                        ),
                      )
                      .toList(),
                  onChanged: (value) => setState(() => _typeId = value),
                ),
                const SizedBox(height: 14),
                OutlinedButton.icon(
                  onPressed: _pickDate,
                  icon: const Icon(Icons.calendar_today_outlined),
                  label: Text(
                    'Date : ${_date.day}/${_date.month}/${_date.year}',
                  ),
                ),
                const SizedBox(height: 14),
                DropdownButtonFormField<String>(
                  initialValue: _bareme,
                  decoration: const InputDecoration(labelText: 'Barème'),
                  items: const [
                    DropdownMenuItem(value: '10', child: Text('Sur 10')),
                    DropdownMenuItem(value: '20', child: Text('Sur 20')),
                  ],
                  onChanged: (value) {
                    if (value != null) setState(() => _bareme = value);
                  },
                ),
                const SizedBox(height: 14),
                TextFormField(
                  controller: _coefficient,
                  keyboardType: const TextInputType.numberWithOptions(
                    decimal: true,
                  ),
                  decoration: const InputDecoration(
                    labelText: 'Coefficient',
                    prefixIcon: Icon(Icons.balance_outlined),
                  ),
                  validator: (value) {
                    final number = double.tryParse(
                      (value ?? '').replaceAll(',', '.'),
                    );
                    return number == null || number <= 0
                        ? 'Saisissez un coefficient positif.'
                        : null;
                  },
                ),
                const SizedBox(height: 22),
                FilledButton.icon(
                  onPressed: _busy ? null : _submit,
                  icon: const Icon(Icons.arrow_forward),
                  label: Text(
                    _busy ? 'Création…' : 'Créer et saisir les notes',
                  ),
                ),
              ],
            ),
          );
        },
      ),
    );
  }
}

class TeacherEvaluationScreen extends StatefulWidget {
  const TeacherEvaluationScreen({
    super.key,
    required this.api,
    required this.evaluationId,
  });

  final MobileApi api;
  final int evaluationId;

  @override
  State<TeacherEvaluationScreen> createState() =>
      _TeacherEvaluationScreenState();
}

class _TeacherEvaluationScreenState extends State<TeacherEvaluationScreen> {
  late Future<Map<String, dynamic>> _evaluation;
  final Map<int, TextEditingController> _values = {};
  final Map<int, bool> _absent = {};
  bool _busy = false;

  String get _path => 'teacher/evaluations/${widget.evaluationId}/';

  @override
  void initState() {
    super.initState();
    _evaluation = _load();
  }

  Future<Map<String, dynamic>> _load() async {
    final data = await widget.api.get(_path);
    for (final controller in _values.values) {
      controller.dispose();
    }
    _values.clear();
    _absent.clear();
    for (final student in (data['students'] as List<dynamic>)) {
      final item = student as Map<String, dynamic>;
      final id = item['id'] as int;
      _values[id] = TextEditingController(text: item['value'] as String? ?? '');
      _absent[id] = item['absence'] != 'aucune';
    }
    return data;
  }

  Future<void> _reload() async {
    setState(() => _evaluation = _load());
    await _evaluation;
  }

  @override
  void dispose() {
    for (final controller in _values.values) {
      controller.dispose();
    }
    super.dispose();
  }

  Future<void> _save(
    List<Map<String, dynamic>> students, {
    required bool submit,
  }) async {
    if (_busy) return;
    if (submit) {
      final confirm = await showDialog<bool>(
        context: context,
        builder: (context) => AlertDialog(
          title: const Text('Soumettre les notes ?'),
          content: const Text(
            'Après soumission, la saisie sera verrouillée jusqu’à un éventuel renvoi.',
          ),
          actions: [
            TextButton(
              onPressed: () => Navigator.pop(context, false),
              child: const Text('Annuler'),
            ),
            FilledButton(
              onPressed: () => Navigator.pop(context, true),
              child: const Text('Soumettre'),
            ),
          ],
        ),
      );
      if (confirm != true) return;
    }

    setState(() => _busy = true);
    try {
      final result = await widget.api.post(_path, {
        'submit': submit,
        'notes': students.map((student) {
          final id = student['id'] as int;
          final rawValue = _values[id]!.text.trim();
          return {
            'student_id': id,
            'value': _absent[id] == true || rawValue.isEmpty ? null : rawValue,
            'absent': _absent[id] ?? false,
          };
        }).toList(),
      });
      if (submit && mounted) {
        Navigator.of(context).pop(true);
      } else {
        if (!mounted) return;
        _message(
          context,
          result['message'] as String? ?? 'Brouillon enregistré.',
        );
        await _reload();
      }
    } on ApiException catch (error) {
      if (mounted) _message(context, error.message);
    } finally {
      if (mounted) setState(() => _busy = false);
    }
  }

  @override
  Widget build(BuildContext context) {
    return Scaffold(
      appBar: AppBar(title: const Text('Saisie des notes')),
      body: FutureBuilder<Map<String, dynamic>>(
        future: _evaluation,
        builder: (context, snapshot) {
          if (snapshot.hasError) {
            return _ErreurListe(message: '${snapshot.error}', onRetry: _reload);
          }
          if (!snapshot.hasData) {
            return const Center(child: CircularProgressIndicator());
          }
          final evaluation =
              snapshot.data!['evaluation'] as Map<String, dynamic>;
          final students = (snapshot.data!['students'] as List<dynamic>)
              .cast<Map<String, dynamic>>();
          final editable = evaluation['status'] == 'brouillon';
          return Column(
            children: [
              Expanded(
                child: ListView(
                  padding: const EdgeInsets.all(16),
                  children: [
                    Text(
                      evaluation['subject'] as String,
                      style: Theme.of(context).textTheme.headlineSmall
                          ?.copyWith(fontWeight: FontWeight.w800),
                    ),
                    const SizedBox(height: 5),
                    Text(
                      '${evaluation['classroom']} · ${evaluation['type']} · ${evaluation['date']} · /${evaluation['bareme']}',
                    ),
                    const SizedBox(height: 14),
                    if (evaluation['motif_renvoi'] != '')
                      _CarteInfo(
                        'Renvoyée par l’administration : ${evaluation['motif_renvoi']}',
                      ),
                    if (!editable)
                      const _CarteInfo(
                        'Cette évaluation est verrouillée après soumission.',
                      ),
                    if (students.isEmpty)
                      const _CarteInfo(
                        'Aucun étudiant n’est inscrit dans cette classe.',
                      ),
                    const SizedBox(height: 8),
                    ...students.map((student) {
                      final id = student['id'] as int;
                      return Card(
                        margin: const EdgeInsets.only(bottom: 10),
                        child: Padding(
                          padding: const EdgeInsets.all(14),
                          child: Column(
                            crossAxisAlignment: CrossAxisAlignment.start,
                            children: [
                              Text(
                                student['name'] as String,
                                style: const TextStyle(
                                  fontWeight: FontWeight.w700,
                                ),
                              ),
                              Text(
                                student['matricule'] as String,
                                style: TextStyle(
                                  color: Colors.blueGrey.shade700,
                                  fontSize: 13,
                                ),
                              ),
                              const SizedBox(height: 12),
                              if (editable)
                                Row(
                                  children: [
                                    Expanded(
                                      child: TextField(
                                        controller: _values[id],
                                        enabled: !_absent[id]!,
                                        keyboardType:
                                            const TextInputType.numberWithOptions(
                                              decimal: true,
                                            ),
                                        decoration: const InputDecoration(
                                          labelText: 'Note',
                                          hintText: 'Sur le barème',
                                        ),
                                      ),
                                    ),
                                    const SizedBox(width: 12),
                                    Expanded(
                                      child: DropdownButtonFormField<bool>(
                                        initialValue: _absent[id] ?? false,
                                        decoration: const InputDecoration(
                                          labelText: 'Présence',
                                        ),
                                        items: const [
                                          DropdownMenuItem(
                                            value: false,
                                            child: Text('Présent'),
                                          ),
                                          DropdownMenuItem(
                                            value: true,
                                            child: Text('Absent'),
                                          ),
                                        ],
                                        onChanged: (value) => setState(
                                          () => _absent[id] = value ?? false,
                                        ),
                                      ),
                                    ),
                                  ],
                                )
                              else
                                Text(
                                  student['value'] as String? ??
                                      (student['absence'] == 'aucune'
                                          ? '—'
                                          : 'Absent'),
                                ),
                            ],
                          ),
                        ),
                      );
                    }),
                  ],
                ),
              ),
              if (editable)
                SafeArea(
                  top: false,
                  child: Padding(
                    padding: const EdgeInsets.fromLTRB(16, 8, 16, 12),
                    child: Row(
                      children: [
                        Expanded(
                          child: OutlinedButton(
                            onPressed: _busy
                                ? null
                                : () => _save(students, submit: false),
                            child: const Text('Enregistrer'),
                          ),
                        ),
                        const SizedBox(width: 10),
                        Expanded(
                          child: FilledButton(
                            onPressed: _busy
                                ? null
                                : () => _save(students, submit: true),
                            child: Text(_busy ? 'Envoi…' : 'Soumettre'),
                          ),
                        ),
                      ],
                    ),
                  ),
                ),
            ],
          );
        },
      ),
    );
  }
}

class _StatutChip extends StatelessWidget {
  const _StatutChip({required this.label, required this.status});

  final String label;
  final String status;

  @override
  Widget build(BuildContext context) {
    final color = switch (status) {
      'brouillon' => const Color(0xFF475569),
      'soumis' => const Color(0xFFB45309),
      'valide' => const Color(0xFF1D4ED8),
      'publie' => const Color(0xFF047857),
      _ => const Color(0xFF475569),
    };
    return Container(
      padding: const EdgeInsets.symmetric(horizontal: 9, vertical: 5),
      decoration: BoxDecoration(
        color: color.withValues(alpha: .10),
        borderRadius: BorderRadius.circular(20),
      ),
      child: Text(
        label,
        style: TextStyle(
          color: color,
          fontSize: 11,
          fontWeight: FontWeight.w700,
        ),
      ),
    );
  }
}

class _CarteInfo extends StatelessWidget {
  const _CarteInfo(this.message);

  final String message;

  @override
  Widget build(BuildContext context) {
    return Card(
      child: Padding(padding: const EdgeInsets.all(16), child: Text(message)),
    );
  }
}

class _ErreurListe extends StatelessWidget {
  const _ErreurListe({required this.message, required this.onRetry});

  final String message;
  final Future<void> Function() onRetry;

  @override
  Widget build(BuildContext context) {
    return Center(
      child: Padding(
        padding: const EdgeInsets.all(24),
        child: Column(
          mainAxisSize: MainAxisSize.min,
          children: [
            Text(message, textAlign: TextAlign.center),
            const SizedBox(height: 12),
            FilledButton(onPressed: onRetry, child: const Text('Réessayer')),
          ],
        ),
      ),
    );
  }
}

void _message(BuildContext context, String message) {
  ScaffoldMessenger.of(context)
    ..hideCurrentSnackBar()
    ..showSnackBar(SnackBar(content: Text(message)));
}
