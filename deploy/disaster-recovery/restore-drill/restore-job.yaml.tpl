apiVersion: batch/v1
kind: Job
metadata:
  name: monitoring-pvc-restore
  namespace: monitoring-restore-drill
  labels:
    app.kubernetes.io/part-of: kubeops-dr-restore-drill
spec:
  backoffLimit: 0
  activeDeadlineSeconds: 3600
  template:
    metadata:
      labels:
        app.kubernetes.io/part-of: kubeops-dr-restore-drill
    spec:
      restartPolicy: Never
      automountServiceAccountToken: false
      containers:
        - name: restore
          image: busybox:1.36
          imagePullPolicy: IfNotPresent
          command:
            - /bin/sh
            - -ec
            - |
              set -eu

              restore_component() {
                component="$1"
                target="$2"
                archive="/backup/${component}-data.tar.gz"

                test -f "$archive"
                mkdir -p "$target"
                echo "Restoring $component..."
                tar -xzf "$archive" -C "$target"

                files="$(find "$target" -type f | wc -l)"
                test "$files" -gt 0

                size="$(du -sh "$target" | cut -f1)"
                echo "RESTORE_OK component=$component files=$files size=$size"
              }

              restore_component prometheus /restore/prometheus
              restore_component grafana /restore/grafana
              restore_component loki /restore/loki
              restore_component alertmanager /restore/alertmanager

              test -f /restore/grafana/grafana.db
              test -f /restore/alertmanager/nflog
              test -f /restore/alertmanager/silences

              echo "GRAFANA_DATABASE_CHECK=PASS"
              echo "ALERTMANAGER_STATE_CHECK=PASS"
              echo "ALL_FOUR_PVC_RESTORES_VERIFIED"
          securityContext:
            runAsUser: 0
            runAsGroup: 0
            allowPrivilegeEscalation: false
            seccompProfile:
              type: RuntimeDefault
          resources:
            requests:
              cpu: 50m
              memory: 64Mi
            limits:
              cpu: 500m
              memory: 512Mi
          volumeMounts:
            - name: backup
              mountPath: /backup
              readOnly: true
            - name: prometheus-data
              mountPath: /restore/prometheus
            - name: grafana-data
              mountPath: /restore/grafana
            - name: loki-data
              mountPath: /restore/loki
            - name: alertmanager-data
              mountPath: /restore/alertmanager
      volumes:
        - name: backup
          hostPath:
            path: __BACKUP_DIR_QUOTED__
            type: Directory
        - name: prometheus-data
          persistentVolumeClaim:
            claimName: restore-prometheus-data
        - name: grafana-data
          persistentVolumeClaim:
            claimName: restore-grafana-data
        - name: loki-data
          persistentVolumeClaim:
            claimName: restore-loki-data
        - name: alertmanager-data
          persistentVolumeClaim:
            claimName: restore-alertmanager-data
