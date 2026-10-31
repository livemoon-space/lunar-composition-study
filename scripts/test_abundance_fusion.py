"""Offline checks for the experimental reconstruction benchmark."""
import unittest
import numpy as np

from audit_abundance_fusion import features, fit, predict, split_masks, fill_missing, metrics


class FusionChecks(unittest.TestCase):
    def test_censored_wac_is_a_category_not_a_one_percent_measurement(self):
        donor = np.array([[10., 2.]]*4)
        x = features(donor, np.array([1., .4, 4., -1.]), np.zeros(4), np.zeros(4), 'joint')
        np.testing.assert_equal(x[0], x[1])
        # Four geographic terms per predictor: excess, squared excess,
        # below-detection flag, missing/unusable flag.
        self.assertEqual(x[0, 8*4], 1)
        self.assertEqual(x[0, 9*4], 0)
        self.assertEqual(x[2, 6*4], 2)
        self.assertEqual(x[3, 9*4], 1)

    def test_block_fit_calibration_and_test_are_disjoint(self):
        lon, lat = np.meshgrid(np.arange(-179.875, 180, .25), np.arange(-64.875, 65, .25))
        for kind, fold in [('blocks', 2), ('strips', 1)]:
            train, cal, test = split_masks(lon.ravel(), lat.ravel(), kind, fold)
            self.assertFalse(np.any(train & cal | train & test | cal & test))
            self.assertTrue(train.any() and cal.any() and test.any())
        # Chang'e-6's entire 20-degree block stays reserved in every partition.
        for kind, fold in [('blocks', 0), ('strips', 0)]:
            masks = split_masks(np.array([-153.9855]), np.array([-41.6384]), kind, fold)
            self.assertFalse(any(m[0] for m in masks))

    def test_bivariate_model_can_recover_cross_variable_signal(self):
        rng = np.random.default_rng(731)
        donor = rng.uniform(1, 10, (3000, 2))
        target = np.column_stack([2+donor[:, 0]+.7*donor[:, 1], 1+.5*donor[:, 0]+donor[:, 1]])
        wac = np.full(3000, -1.)
        x = features(donor, wac, np.zeros(3000), np.zeros(3000), 'joint')
        model = fit(x[:2000], target[:2000])
        reconstructed = predict(model, x[2000:])
        self.assertLess(np.sqrt(np.mean((reconstructed-target[2000:])**2)), .05)

    def test_fills_only_missing_values(self):
        source = np.array([[4., -1.], [-1., 2.], [-1., -1.]])
        result = fill_missing(source, np.array([0, 1]), np.array([[9., 8.], [7., 6.]]))
        np.testing.assert_equal(result, [[4., 8.], [7., 2.], [-1., -1.]])

    def test_metrics_do_not_call_source_reconstruction_ground_truth(self):
        result = metrics(np.array([[8., 1.], [16., 6.]]), np.array([[8., 1.], [16., 6.]]))
        self.assertEqual(result['jointClassAgreement'], 1)
        np.testing.assert_equal(result['RMSE'], [0., 0.])


if __name__ == '__main__':
    unittest.main()
