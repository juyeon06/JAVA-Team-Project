package JAVATEAM;
import java.util.Arrays;
import java.util.List;

/**
 * RESULT_CALC (P1, 필수): 평균 시세 산출 - 평균가 / 최고가 / 최저가 (+ 중앙값)
 * 비정상 가격(케이스·부품 같은 너무 싼 매물, 허위매물 같은 너무 비싼 매물)은 아웃라이어로 제외한다.
 *   1) 중앙값의 30% ~ 300% 밖은 제외
 *   2) 데이터가 8건 이상이면 IQR(사분위 범위) 방식도 함께 적용
 */
public record resultcalc(int total, int used, int avg, int median, int min, int max) {

    public static resultcalc calc(List<product> items) {
        int[] all = items.stream().mapToInt(product::price).filter(p -> p > 0).sorted().toArray();
        if (all.length == 0) return new resultcalc(0, 0, 0, 0, 0, 0);

        double med = median(all);
        double lo = med * 0.3, hi = med * 3;
        if (all.length >= 8) {
            double q1 = pct(all, 0.25), q3 = pct(all, 0.75), iqr = q3 - q1;
            if (iqr > 0) { lo = Math.max(lo, q1 - 1.5 * iqr); hi = Math.min(hi, q3 + 1.5 * iqr); }
        }
        final double flo = lo, fhi = hi;
        int[] f = Arrays.stream(all).filter(p -> p >= flo && p <= fhi).toArray();
        if (f.length == 0) f = all;

        return new resultcalc(all.length, f.length,
                (int) Math.round(Arrays.stream(f).average().orElse(0)),
                (int) Math.round(median(f)), f[0], f[f.length - 1]);
    }

    private static double median(int[] a) {
        int n = a.length;
        return n % 2 == 1 ? a[n / 2] : (a[n / 2 - 1] + a[n / 2]) / 2.0;
    }

    private static double pct(int[] a, double q) {
        double pos = q * (a.length - 1);
        int i = (int) Math.floor(pos), j = Math.min(i + 1, a.length - 1);
        return a[i] + (a[j] - a[i]) * (pos - i);
    }
}
