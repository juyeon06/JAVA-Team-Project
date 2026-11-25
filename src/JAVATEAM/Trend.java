package JAVATEAM;
import javax.swing.*;
import java.awt.*;
import java.awt.event.MouseAdapter;
import java.awt.event.MouseEvent;
import java.awt.event.WindowAdapter;
import java.awt.event.WindowEvent;
import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.nio.file.*;
import java.util.ArrayList;
import java.util.HashMap;
import java.util.List;
import java.util.Map;

/**
 * MAIN_TREND (P3, 선택) - 인기 검색어 1~10위
 * 검색할 때마다 trend.dat 에 "시각(ms)\t키워드" 를 기록하고,
 * 점수 = 최근 24시간 검색수 + 급상승 가산점(최근 24h - 직전 24h, 음수면 0) 으로 순위를 매긴다.
 * 항목을 클릭하면 MAIN_SEARCH 로 바로 검색한다. (단독 실행 가능: java MAIN_TREND)
 */
public class Trend extends JFrame {
    private static final Path FILE = Paths.get("trend.dat");
    private final DefaultListModel<String> model = new DefaultListModel<>();
    private final JList<String> jlist = new JList<>(model);
    private List<String> keywords = new ArrayList<>();

    public Trend() {
        super("인기 검색어");
        setDefaultCloseOperation(DISPOSE_ON_CLOSE);
        jlist.setFont(jlist.getFont().deriveFont(15f));
        jlist.addMouseListener(new MouseAdapter() {
            @Override public void mouseClicked(MouseEvent e) {
                int idx = jlist.locationToIndex(e.getPoint());
                if (idx >= 0 && idx < keywords.size()) Mainframe.open(keywords.get(idx));
            }
        });
        setLayout(new BorderLayout());
        JLabel title = new JLabel("  인기 검색어 TOP 10 (클릭하면 바로 검색)");
        title.setBorder(BorderFactory.createEmptyBorder(10, 0, 6, 0));
        add(title, BorderLayout.NORTH);
        add(new JScrollPane(jlist), BorderLayout.CENTER);

        addWindowListener(new WindowAdapter() {
            @Override public void windowActivated(WindowEvent e) { refresh(); }
        });
        refresh();
        setSize(320, 420);
        setLocationRelativeTo(null);
    }

    public void refresh() {
        keywords = top(10);
        model.clear();
        if (keywords.isEmpty()) { model.addElement("(검색 기록이 없습니다)"); return; }
        for (int i = 0; i < keywords.size(); i++) model.addElement((i + 1) + "위   " + keywords.get(i));
    }

    public static void record(String keyword) {
        try {
            Files.writeString(FILE, System.currentTimeMillis() + "\t" + keyword + "\n",
                    StandardCharsets.UTF_8, StandardOpenOption.CREATE, StandardOpenOption.APPEND);
        } catch (IOException ignore) { }
    }

    public static List<String> top(int n) {
        long now = System.currentTimeMillis(), day = 24L * 60 * 60 * 1000;
        Map<String, int[]> cnt = new HashMap<>(); // [최근24h, 직전24h]
        try {
            if (!Files.exists(FILE)) return new ArrayList<>();
            for (String line : Files.readAllLines(FILE, StandardCharsets.UTF_8)) {
                String[] p = line.split("\t", 2);
                if (p.length < 2) continue;
                long t;
                try { t = Long.parseLong(p[0]); } catch (NumberFormatException e) { continue; }
                if (t < now - 2 * day) continue;
                int[] c = cnt.computeIfAbsent(p[1], k -> new int[2]);
                if (t >= now - day) c[0]++; else c[1]++;
            }
        } catch (IOException e) { return new ArrayList<>(); }

        List<Map.Entry<String, int[]>> entries = new ArrayList<>(cnt.entrySet());
        entries.sort((a, b) -> {
            int sa = a.getValue()[0] + Math.max(a.getValue()[0] - a.getValue()[1], 0);
            int sb = b.getValue()[0] + Math.max(b.getValue()[0] - b.getValue()[1], 0);
            return sb != sa ? Integer.compare(sb, sa) : Integer.compare(b.getValue()[0], a.getValue()[0]);
        });
        List<String> out = new ArrayList<>();
        for (int i = 0; i < Math.min(n, entries.size()); i++) out.add(entries.get(i).getKey());
        return out;
    }

    public static void main(String[] args) {
        SwingUtilities.invokeLater(() -> new Trend().setVisible(true));
    }
}
