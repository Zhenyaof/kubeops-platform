import unittest
from unittest.mock import patch

import scripts.validate_monitoring_adoption as validator


class MonitoringAdoptionTests(unittest.TestCase):

    def setUp(self):
        self.expected_pvc = {
            "spec": {
                "storageClassName": "local-path",
                "accessModes": ["ReadWriteOnce"],
                "resources": {
                    "requests": {"storage": "1Gi"}
                },
            }
        }
        self.live_pvc = {
            "spec": {
                "storageClassName": "local-path",
                "accessModes": ["ReadWriteOnce"],
                "resources": {
                    "requests": {"storage": "1Gi"}
                },
            }
        }

    def test_matching_pvc_specification_passes(self):
        validator.validate_pvc_spec(
            self.expected_pvc, self.live_pvc
        )

    def test_storage_class_mismatch_fails(self):
        self.live_pvc["spec"]["storageClassName"] = "other-storage"

        with self.assertRaisesRegex(
            validator.ValidationError, "Storage class mismatch"
        ):
            validator.validate_pvc_spec(
                self.expected_pvc, self.live_pvc
            )

    def test_access_mode_mismatch_fails(self):
        self.live_pvc["spec"]["accessModes"] = ["ReadWriteMany"]

        with self.assertRaisesRegex(
            validator.ValidationError, "Access mode mismatch"
        ):
            validator.validate_pvc_spec(
                self.expected_pvc, self.live_pvc
            )

    def test_storage_capacity_mismatch_fails(self):
        self.live_pvc["spec"]["resources"]["requests"]["storage"] = "2Gi"

        with self.assertRaisesRegex(
            validator.ValidationError, "Storage capacity mismatch"
        ):
            validator.validate_pvc_spec(
                self.expected_pvc, self.live_pvc
            )

    def test_untracked_resource_is_allowed(self):
        resource = {"metadata": {"annotations": {}, "labels": {}}}

        validator.validate_tracking_ownership(
            resource, "annotation", "app.kubernetes.io/instance"
        )

    def test_conflicting_annotation_owner_is_rejected(self):
        resource = {
            "metadata": {
                "annotations": {
                    "argocd.argoproj.io/tracking-id":
                        "another-app:apps/Deployment:monitoring/prometheus"
                }
            }
        }

        with self.assertRaisesRegex(
            validator.ValidationError, "another-app"
        ):
            validator.validate_tracking_ownership(
                resource, "annotation", "app.kubernetes.io/instance"
            )

    def test_conflicting_instance_label_is_rejected(self):
        resource = {
            "metadata": {
                "labels": {
                    "app.kubernetes.io/instance": "another-app"
                }
            }
        }

        with self.assertRaisesRegex(
            validator.ValidationError, "another-app"
        ):
            validator.validate_tracking_ownership(
                resource, "label", "app.kubernetes.io/instance"
            )

    def test_tracking_configuration_defaults_to_annotation(self):
        with patch.object(
            validator,
            "get_live_resource",
            return_value={"data": {}},
        ):
            method, label_key = validator.get_tracking_configuration()

        self.assertEqual(method, "annotation")
        self.assertEqual(label_key, "app.kubernetes.io/instance")

    def test_unready_deployment_is_rejected(self):
        resource = {
            "kind": "Deployment",
            "metadata": {"name": "prometheus"},
            "spec": {"replicas": 1},
            "status": {"readyReplicas": 0},
        }

        with self.assertRaisesRegex(
            validator.ValidationError, "ready replicas"
        ):
            validator.validate_readiness(resource)


if __name__ == "__main__":
    unittest.main()
