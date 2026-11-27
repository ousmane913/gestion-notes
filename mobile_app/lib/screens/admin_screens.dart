// ignore: deprecated_member_use
import 'package:flutter/material.dart';

import '../api_client.dart';

class AdminEvaluationsScreen extends StatefulWidget {
  const AdminEvaluationsScreen({super.key, required this.api});

  final MobileApi api;

  @override
  State<AdminEvaluationsScreen> createState() => _AdminEvaluationsScreenState();
}

class _AdminEvaluationsScreenState extends State<AdminEvaluationsScreen> {
  late Future<Map<String, dynamic>> _data;

  @override
  void initState() {
    super.initState();
    _data = widget.api.get('admin/evaluations/');
  }

  Future<void> _reload() async {
    setState(() => _data = widget.api.get('admin/evaluations/'));
    await _data;
  }

  Future<void> _open(Map<String, dynamic> evaluation) async {
    await Navigator.of(context).push<void>(
      MaterialPageRoute(
        builder: (_) => AdminEvaluationScreen(
          api: widget.api,
          evaluationId: evaluation['id'] as int,
        ),
      ),
    );
    _reload();
  }

  @override
  Widget build(BuildContext context) {
    return FutureBuilder<Map<String, dynamic>>(
      future: _data,
      builder: (context, snapshot) {
        if (snapshot.hasError) {
          return _ErreurAdmin(message: '${snapshot.error}', onRetry: _reload);
        }
        if (!snapshot.hasData) {
          return const Center(child: CircularProgressIndicator());
        }
        final counts = snapshot.data!['counts'] as Map<String, dynamic>;
        final evaluations = (snapshot.data!['evaluations'] as List<dynamic>)
            .cast<Map<String, dynamic>>();
        return RefreshIndicator(
          onRefresh: _reload,
          child: ListView(
            physics: const AlwaysScrollableScrollPhysics(),
            padding: const EdgeInsets.all(16),
            children: [
              Text(
                'Vue d’ensemble',
                style: Theme.of(context).textTheme.headlineSmall
                    ?.copyWith(fontWeight: FontWeight.w800),
              ),
              const SizedBox(height: 3),
              Text(
                'Suivez le cycle de validation et de publication.',
                style: TextStyle(color: Colors.blueGrey.shade600),
              ),
              const SizedBox(height: 12),
              Row(
                children: [
                  Expanded(
                    child: _Compteur(
                      label: 'À valider',
                      value: counts['soumis'] as int? ?? 0,
                      color: const Color(0xFFB45309),
                    ),
                  ),
                  const SizedBox(width: 8),
                  Expanded(
                    child: _Compteur(
                      label: 'À publier',
                      value: counts['valide'] as int? ?? 0,
                      color: const Color(0xFF1D4ED8),
                    ),
                  ),
                  const SizedBox(width: 8),
                  Expanded(
                    child: _Compteur(
                      label: 'Publiées',
                      value: counts['publie'] as int? ?? 0,
                      color: const Color(0xFF047857),
                    ),
                  ),
                ],
              ),
              const SizedBox(height: 16),
              if (evaluations.isEmpty)
                const _InfoAdmin('Aucune évaluation.')
              else
                ...evaluations.map(
                  (evaluation) => Card(
                    margin: const EdgeInsets.only(bottom: 10),
                    child: ListTile(
                      onTap: () => _open(evaluation),
                      contentPadding: const EdgeInsets.symmetric(
                        horizontal: 16,
                        vertical: 8,
                      ),
                      title: Text(
                        evaluation['subject'] as String,
                        style: const TextStyle(fontWeight: FontWeight.w700),
                      ),
                      subtitle: Padding(
                        padding: const EdgeInsets.only(top: 6),
                        child: Column(
                          crossAxisAlignment: CrossAxisAlignment.start,
                          children: [
                            Text(
                              '${evaluation['classroom']} · ${evaluation['type']} · ${evaluation['date']}',
                            ),
                            if ((evaluation['a_statuer'] as int? ?? 0) > 0)
                              Text(
                                '${evaluation['a_statuer']} absence(s) à statuer',
                                style: const TextStyle(
                                  color: Color(0xFFB45309),
                                  fontWeight: FontWeight.w700,
                                ),
                              ),
                          ],
                        ),
                      ),
                      trailing: _StatusChip(
                        label: evaluation['status_label'] as String,
                        status: evaluation['status'] as String,
                      ),
                    ),
                  ),
                ),
            ],
          ),
        );
      },
    );
  }
}

class AdminEvaluationScreen extends StatefulWidget {
  const AdminEvaluationScreen({
    super.key,
    required this.api,
    required this.evaluationId,
  });

  final MobileApi api;
  final int evaluationId;

  @override
  State<AdminEvaluationScreen> createState() => _AdminEvaluationScreenState();
}

class _AdminEvaluationScreenState extends State<AdminEvaluationScreen> {
  late Future<Map<String, dynamic>> _data;
  bool _busy = false;

  String get _path => 'admin/evaluations/${widget.evaluationId}/';

  @override
  void initState() {
    super.initState();
    _data = widget.api.get(_path);
  }

  Future<void> _reload() async {
    setState(() => _data = widget.api.get(_path));
    await _data;
  }

  Future<void> _action(String action, {Map<String, dynamic>? extra}) async {
    setState(() => _busy = true);
    try {
      final result = await widget.api.post(_path, {
        'action': action,
        ...?extra,
      });
      _notify(result['message'] as String? ?? 'Action effectuée.');
      await _reload();
    } on ApiException catch (error) {
      _notify(error.message);
    } finally {
      if (mounted) setState(() => _busy = false);
    }
  }

  Future<void> _askReturn() async {
    final controller = TextEditingController();
    final motif = await showDialog<String>(
      context: context,
      builder: (context) => AlertDialog(
        title: const Text('Renvoyer à l’enseignant'),
        content: TextField(
          controller: controller,
          autofocus: true,
          maxLines: 3,
          decoration: const InputDecoration(labelText: 'Motif obligatoire'),
        ),
        actions: [
          TextButton(
            onPressed: () => Navigator.pop(context),
            child: const Text('Annuler'),
          ),
          FilledButton(
            onPressed: () => Navigator.pop(context, controller.text.trim()),
            child: const Text('Renvoyer'),
          ),
        ],
      ),
    );
    controller.dispose();
    if (motif != null && motif.isNotEmpty) {
      _action('renvoyer', extra: {'motif': motif});
    }
  }

  Future<void> _correct(Map<String, dynamic> student) async {
    final controller = TextEditingController(
      text: student['value'] as String? ?? '',
    );
    final value = await showDialog<String>(
      context: context,
      builder: (context) => AlertDialog(
        title: Text('Corriger ${student['student_name']}'),
        content: TextField(
          controller: controller,
          keyboardType: const TextInputType.numberWithOptions(decimal: true),
          decoration: const InputDecoration(labelText: 'Nouvelle note'),
        ),
        actions: [
          TextButton(
            onPressed: () => Navigator.pop(context),
            child: const Text('Annuler'),
          ),
          FilledButton(
            onPressed: () => Navigator.pop(context, controller.text.trim()),
            child: const Text('Enregistrer'),
          ),
        ],
      ),
    );
    controller.dispose();
    if (value != null && value.isNotEmpty) {
      _action(
        'corriger',
        extra: {'note_id': student['id'], 'value': value.replaceAll(',', '.')},
      );
    }
  }

  void _notify(String message) {
    if (!mounted) return;
    ScaffoldMessenger.of(context)
      ..hideCurrentSnackBar()
      ..showSnackBar(SnackBar(content: Text(message)));
  }

  @override
  Widget build(BuildContext context) {
    return Scaffold(
      appBar: AppBar(title: const Text('Détail de l’évaluation')),
      body: FutureBuilder<Map<String, dynamic>>(
        future: _data,
        builder: (context, snapshot) {
          if (snapshot.hasError) {
            return _ErreurAdmin(message: '${snapshot.error}', onRetry: _reload);
          }
          if (!snapshot.hasData) {
            return const Center(child: CircularProgressIndicator());
          }
          final evaluation =
              snapshot.data!['evaluation'] as Map<String, dynamic>;
          final students = (snapshot.data!['students'] as List<dynamic>)
              .cast<Map<String, dynamic>>();
          final status = evaluation['status'] as String;
          final pending = evaluation['a_statuer'] as int? ?? 0;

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
                    const SizedBox(height: 6),
                    Text(
                      '${evaluation['classroom']} · ${evaluation['type']} · ${evaluation['date']} · /${evaluation['bareme']}',
                    ),
                    const SizedBox(height: 12),
                    _StatusChip(
                      label: evaluation['status_label'] as String,
                      status: status,
                    ),
                    if (status == 'soumis' && pending > 0) ...[
                      const SizedBox(height: 10),
                      _InfoAdmin('$pending absence(s) restent à statuer.'),
                    ],
                    const SizedBox(height: 12),
                    ...students.map((student) {
                      final absence = student['absence'] as String;
                      final noteId = student['id'] as int?;
                      return Card(
                        margin: const EdgeInsets.only(bottom: 9),
                        child: Padding(
                          padding: const EdgeInsets.all(14),
                          child: Column(
                            crossAxisAlignment: CrossAxisAlignment.start,
                            children: [
                              Row(
                                children: [
                                  Expanded(
                                    child: Text(
                                      student['student_name'] as String,
                                      style: const TextStyle(
                                        fontWeight: FontWeight.w700,
                                      ),
                                    ),
                                  ),
                                  Text(student['matricule'] as String),
                                ],
                              ),
                              const SizedBox(height: 5),
                              Text(
                                absence == 'aucune'
                                    ? 'Note : ${student['value'] ?? '—'}'
                                    : student['absence_label'] as String,
                              ),
                              if (status == 'soumis' &&
                                  absence == 'a_statuer' &&
                                  noteId != null) ...[
                                const SizedBox(height: 10),
                                Wrap(
                                  spacing: 8,
                                  children: [
                                    OutlinedButton(
                                      onPressed: _busy
                                          ? null
                                          : () => _action(
                                              'absence',
                                              extra: {
                                                'note_id': noteId,
                                                'decision': 'justifiee',
                                              },
                                            ),
                                      child: const Text('Justifiée'),
                                    ),
                                    OutlinedButton(
                                      onPressed: _busy
                                          ? null
                                          : () => _action(
                                              'absence',
                                              extra: {
                                                'note_id': noteId,
                                                'decision': 'injustifiee',
                                              },
                                            ),
                                      child: const Text('Injustifiée'),
                                    ),
                                  ],
                                ),
                              ],
                              if (status == 'publie' &&
                                  absence == 'aucune' &&
                                  noteId != null)
                                Align(
                                  alignment: Alignment.centerRight,
                                  child: TextButton.icon(
                                    onPressed: _busy
                                        ? null
                                        : () => _correct(student),
                                    icon: const Icon(Icons.edit_outlined),
                                    label: const Text('Corriger'),
                                  ),
                                ),
                            ],
                          ),
                        ),
                      );
                    }),
                  ],
                ),
              ),
              SafeArea(
                top: false,
                child: Padding(
                  padding: const EdgeInsets.fromLTRB(16, 8, 16, 12),
                  child: _ActionsEvaluation(
                    status: status,
                    pending: pending,
                    busy: _busy,
                    onValidate: () => _action('valider'),
                    onPublish: () => _action('publier'),
                    onUnpublish: () => _action('depublier'),
                    onReturn: _askReturn,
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

class _ActionsEvaluation extends StatelessWidget {
  const _ActionsEvaluation({
    required this.status,
    required this.pending,
    required this.busy,
    required this.onValidate,
    required this.onPublish,
    required this.onUnpublish,
    required this.onReturn,
  });

  final String status;
  final int pending;
  final bool busy;
  final VoidCallback onValidate;
  final VoidCallback onPublish;
  final VoidCallback onUnpublish;
  final VoidCallback onReturn;

  @override
  Widget build(BuildContext context) {
    if (status == 'soumis') {
      return Row(
        children: [
          Expanded(
            child: OutlinedButton(
              onPressed: busy ? null : onReturn,
              child: const Text('Renvoyer'),
            ),
          ),
          const SizedBox(width: 10),
          Expanded(
            child: FilledButton(
              onPressed: busy || pending > 0 ? null : onValidate,
              child: const Text('Valider'),
            ),
          ),
        ],
      );
    }
    if (status == 'valide') {
      return SizedBox(
        width: double.infinity,
        child: FilledButton.icon(
          onPressed: busy ? null : onPublish,
          icon: const Icon(Icons.campaign_outlined),
          label: const Text('Publier les notes'),
        ),
      );
    }
    if (status == 'publie') {
      return SizedBox(
        width: double.infinity,
        child: OutlinedButton(
          onPressed: busy ? null : onUnpublish,
          child: const Text('Dépublier'),
        ),
      );
    }
    return const SizedBox.shrink();
  }
}

class AdminJournalScreen extends StatefulWidget {
  const AdminJournalScreen({super.key, required this.api});

  final MobileApi api;

  @override
  State<AdminJournalScreen> createState() => _AdminJournalScreenState();
}

class _AdminJournalScreenState extends State<AdminJournalScreen> {
  late Future<Map<String, dynamic>> _journal;

  @override
  void initState() {
    super.initState();
    _journal = widget.api.get('admin/journal/');
  }

  Future<void> _reload() async {
    setState(() => _journal = widget.api.get('admin/journal/'));
    await _journal;
  }

  @override
  Widget build(BuildContext context) {
    return FutureBuilder<Map<String, dynamic>>(
      future: _journal,
      builder: (context, snapshot) {
        if (snapshot.hasError) {
          return _ErreurAdmin(message: '${snapshot.error}', onRetry: _reload);
        }
        if (!snapshot.hasData) {
          return const Center(child: CircularProgressIndicator());
        }
        final entries = (snapshot.data!['entries'] as List<dynamic>)
            .cast<Map<String, dynamic>>();
        return RefreshIndicator(
          onRefresh: _reload,
          child: ListView(
            physics: const AlwaysScrollableScrollPhysics(),
            padding: const EdgeInsets.all(16),
            children: [
              Text(
                'Journal des opérations',
                style: Theme.of(context).textTheme.headlineSmall
                    ?.copyWith(fontWeight: FontWeight.w800),
              ),
              const SizedBox(height: 12),
              if (entries.isEmpty)
                const _InfoAdmin('Aucune opération enregistrée.')
              else
                ...entries.map(
                  (entry) => Card(
                    margin: const EdgeInsets.only(bottom: 9),
                    child: ListTile(
                      leading: const CircleAvatar(
                        child: Icon(Icons.history, size: 20),
                      ),
                      title: Text(
                        entry['action'] as String,
                        style: const TextStyle(fontWeight: FontWeight.w700),
                      ),
                      subtitle: Text(
                        '${entry['user']} · ${entry['target']}\n${entry['date']}',
                      ),
                      isThreeLine: true,
                    ),
                  ),
                ),
            ],
          ),
        );
      },
    );
  }
}

class _Compteur extends StatelessWidget {
  const _Compteur({
    required this.label,
    required this.value,
    required this.color,
  });

  final String label;
  final int value;
  final Color color;

  @override
  Widget build(BuildContext context) {
    return Container(
      padding: const EdgeInsets.all(12),
      decoration: BoxDecoration(
        color: Colors.white,
        borderRadius: BorderRadius.circular(20),
        border: Border.all(color: const Color(0xFFE7E8F0)),
      ),
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          Container(
            width: 30,
            height: 30,
            decoration: BoxDecoration(
              color: color.withValues(alpha: .10),
              borderRadius: BorderRadius.circular(10),
            ),
            child: Icon(
              switch (label) {
                'À valider' => Icons.fact_check_outlined,
                'À publier' => Icons.campaign_outlined,
                _ => Icons.check_circle_outline_rounded,
              },
              color: color,
              size: 17,
            ),
          ),
          const SizedBox(height: 8),
          Text(
            '$value',
            style: TextStyle(
              color: color,
              fontSize: 23,
              fontWeight: FontWeight.w800,
            ),
          ),
          Text(
            label,
            maxLines: 1,
            overflow: TextOverflow.ellipsis,
            style: TextStyle(
              color: Colors.blueGrey.shade700,
              fontSize: 11,
              fontWeight: FontWeight.w600,
            ),
          ),
        ],
      ),
    );
  }
}

class _StatusChip extends StatelessWidget {
  const _StatusChip({required this.label, required this.status});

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
      padding: const EdgeInsets.symmetric(horizontal: 9, vertical: 6),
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

class _InfoAdmin extends StatelessWidget {
  const _InfoAdmin(this.message);

  final String message;

  @override
  Widget build(BuildContext context) {
    return Card(
      child: Padding(padding: const EdgeInsets.all(16), child: Text(message)),
    );
  }
}

class _ErreurAdmin extends StatelessWidget {
  const _ErreurAdmin({required this.message, required this.onRetry});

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
