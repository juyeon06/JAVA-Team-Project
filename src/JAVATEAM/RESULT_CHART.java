package JAVATEAM;
import javax.swing.*;
import java.awt.*;
import java.time.Instant;
import java.time.ZoneId;
import java.time.format.DateTimeFormatter;
import java.util.*;
import java.util.List;

/**
 * RESULT_CHART (P2, 선택): 최근 1개월 ~ 3개월 가격 변동 추이 선 그래프
 * 매물의 등록(갱신)일을 주 단위로 묶어 플랫폼별 중앙값(아웃라이어 제외)을 선으로 그림
 * ※ 현재 올라와 있는 매물 기준이며, 실제 거래 완료 가격의 과거 기록은 아님
 */
public class resultchart extends JPanel {
    private static final Map<String, Color> COLORS = Map.of(
            main_filter.DAANGN, new Color(240, 130, 40),
            main_filter.BUNJANG, new Color(30, 100, 220));

    private final JComboBox<String> period = new JComboBox<>(new String[]{"최근 1개월", "최근 3개월"});
    private final Canvas canvas = new Canvas();
    private List<product> data = new ArrayList<>();
    private final Map<String, List<double[]>> series = new LinkedHashMap<>(); // 플랫폼 → [x(epoch초), y(가격)]
    private long startSec, endSec;

    public resultchart() {
        setLayout(new BorderLayout());
        JPanel top = new JPanel(new FlowLayout(FlowLayout.LEFT));
        top.add(new JLabel("기간:"));
        top.add(period);
        top.add(new JLabel("  (주 단위 중앙값 / 매물 등록·갱신일 기준)"));
        add(top, BorderLayout.NORTH);
        add(canvas, BorderLayout.CENTER);
        period.addActionListener(e -> rebuild());
        rebuild();
    }

    public void setData(List<product> products) {
        this.data = new ArrayList<>(products);
        rebuild();
    }

    private void rebuild() {
        long days = period.getSelectedIndex() == 0 ? 30 : 90;
        long week = 7L * 86400;
        endSec = System.currentTimeMillis() / 1000;
        startSec = endSec - days * 86400;

        Map<String, TreeMap<Integer, List<product>>> buckets = new LinkedHashMap<>();
        for (product p : data) {
            if (p.time() < startSec || p.time() > endSec) continue;
            int idx = (int) ((p.time() - startSec) / week);
            buckets.computeIfAbsent(p.platform(), k -> new TreeMap<>())
                   .computeIfAbsent(idx, k -> new ArrayList<>()).add(p);
        }
        series.clear();
        for (var e : buckets.entrySet()) {
            List<double[]> pts = new ArrayList<>();
            for (var b : e.getValue().entrySet()) {
                long x = Math.min(endSec, startSec + b.getKey() * week + week / 2);
                pts.add(new double[]{x, resultcalc.calc(b.getValue()).median()});
            }
            series.put(e.getKey(), pts);
        }
        canvas.repaint();
    }

    private class Canvas extends JPanel {
        @Override protected void paintComponent(Graphics g0) {
            super.paintComponent(g0);
            Graphics2D g = (Graphics2D) g0.create();
            g.setRenderingHint(RenderingHints.KEY_ANTIALIASING, RenderingHints.VALUE_ANTIALIAS_ON);
            int w = getWidth(), h = getHeight();
            int L = 80, R = 30, T = 35, B = 35;

            boolean hasPoints = series.values().stream().anyMatch(l -> !l.isEmpty());
            if (!hasPoints) {
                g.drawString("그래프를 그릴 데이터가 부족합니다. (등록일 정보가 있는 매물이 필요합니다)", 20, h / 2);
                g.dispose();
                return;
            }
            double yMin = Double.MAX_VALUE, yMax = 0;
            for (List<double[]> l : series.values())
                for (double[] p : l) { yMin = Math.min(yMin, p[1]); yMax = Math.max(yMax, p[1]); }
            double pad = (yMax - yMin) * 0.15;
            if (pad == 0) pad = yMax * 0.1;
            yMin = Math.max(0, yMin - pad);
            yMax = yMax + pad;

            int pw = w - L - R, ph = h - T - B;
            // 격자 + y축 눈금
            g.setColor(new Color(220, 220, 220));
            for (int i = 0; i <= 4; i++) {
                int y = T + ph * i / 4;
                g.drawLine(L, y, w - R, y);
                g.setColor(Color.DARK_GRAY);
                g.drawString(String.format("%,d", (long) (yMax - (yMax - yMin) * i / 4)), 5, y + 4);
                g.setColor(new Color(220, 220, 220));
            }
            // x축 눈금(날짜)
            DateTimeFormatter f = DateTimeFormatter.ofPattern("MM/dd");
            g.setColor(Color.DARK_GRAY);
            for (int i = 0; i <= 4; i++) {
                long t = startSec + (endSec - startSec) * i / 4;
                String s = Instant.ofEpochSecond(t).atZone(ZoneId.systemDefault()).format(f);
                g.drawString(s, L + pw * i / 4 - 15, h - 12);
            }
            // 선 + 점
            int lx = L;
            for (var e : series.entrySet()) {
                Color c = COLORS.getOrDefault(e.getKey(), Color.GRAY);
                g.setColor(c);
                g.setStroke(new BasicStroke(2f));
                int px = -1, py = -1;
                for (double[] p : e.getValue()) {
                    int x = L + (int) ((p[0] - startSec) / (double) (endSec - startSec) * pw);
                    int y = T + (int) ((yMax - p[1]) / (yMax - yMin) * ph);
                    if (px >= 0) g.drawLine(px, py, x, y);
                    g.fillOval(x - 4, y - 4, 8, 8);
                    px = x; py = y;
                }
                g.fillRect(lx, 10, 12, 12);
                g.setColor(Color.DARK_GRAY);
                g.drawString(e.getKey(), lx + 16, 21);
                lx += 100;
            }
            g.dispose();
        }
    }
}
