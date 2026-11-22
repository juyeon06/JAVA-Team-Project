package JAVATEAM;
import javax.swing.*;
import java.awt.*;
import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.nio.file.*;
import java.util.*;
import java.util.List;
import java.util.concurrent.*;

/**
 * SYS_ALERT (P2, 선택): 키워드 알림 설정.
 * 키워드 + 목표가를 등록해 두면 프로그램이 실행 중인 동안 10분마다 두 플랫폼을 다시 검색해서
 * 목표가 이하 매물이 있으면 팝업으로 알려준다. (alert.dat 에 저장)
 * 너무 싼 액세서리 매물은 중앙값의 30% 미만이면 제외한다.
 */
public class sysalert {
    public record Alert(String keyword, int target) {}

    private static final Path FILE = Paths.get("alert.dat");
    private final JFrame owner;
    private final Set<String> notified = ConcurrentHashMap.newKeySet();
    private ScheduledExecutorService ses;

    public sysalert(JFrame owner) { this.owner = owner; }

    // ---------- 저장 / 불러오기 ----------
    public static List<Alert> load() {
        List<Alert> list = new ArrayList<>();
        try {
            if (!Files.exists(FILE)) return list;
            for (String line : Files.readAllLines(FILE, StandardCharsets.UTF_8)) {
                String[] p = line.split("\t", 2);
                if (p.length < 2) continue;
                try { list.add(new Alert(p[0], Integer.parseInt(p[1]))); } catch (NumberFormatException ignore) { }
            }
        } catch (IOException ignore) { }
        return list;
    }

    private static void save(List<Alert> list) {
        List<String> lines = new ArrayList<>();
        for (Alert a : list) lines.add(a.keyword() + "\t" + a.target());
        try { Files.write(FILE, lines, StandardCharsets.UTF_8); } catch (IOException ignore) { }
    }

    // ---------- 백그라운드 확인 ----------
    public void start() {
        ses = Executors.newSingleThreadScheduledExecutor(r -> {
            Thread t = new Thread(r, "alert-checker");
            t.setDaemon(true);
            return t;
        });
        ses.scheduleWithFixedDelay(() -> {
            try {
                List<String> hits = findHits(true);
                if (!hits.isEmpty())
                    SwingUtilities.invokeLater(() -> JOptionPane.showMessageDialog(owner,
                            String.join("\n", hits), "키워드 알림 - 목표가 이하 매물", JOptionPane.INFORMATION_MESSAGE));
            } catch (Exception ignore) { }
        }, 1, 10, TimeUnit.MINUTES);
    }

    public void stop() { if (ses != null) ses.shutdownNow(); }

    /** 목표가 이하 매물 문구 목록. skipNotified=true 면 이미 알린 매물은 제외 */
    private List<String> findHits(boolean skipNotified) {
        List<String> out = new ArrayList<>();
        for (Alert a : load()) {
            List<product> all = new ArrayList<>();
            try { all.addAll(BunjangClient.search(a.keyword())); } catch (Exception ignore) { }
            try { all.addAll(Daangnclient.search(a.keyword())); } catch (Exception ignore) { }
            if (all.isEmpty()) continue;

            int med = resultcalc.calc(all).median();
            int n = 0;
            for (product p : all) {
                if (p.price() > a.target() || p.price() < med * 0.3) continue;
                String key = p.platform() + "|" + p.url() + "|" + p.name() + "|" + p.price();
                if (skipNotified && !notified.add(key)) continue;
                out.add(String.format("[%s] %s | %s | %,d원", a.keyword(), p.platform(), p.name(), p.price()));
                if (++n >= 5) break;
            }
        }
        return out;
    }

    // ---------- 설정 창 ----------
    public void openDialog() {
        JDialog d = new JDialog(owner, "키워드 알림 설정", true);
        DefaultListModel<String> model = new DefaultListModel<>();
        Runnable reload = () -> {
            model.clear();
            for (Alert a : load()) model.addElement(a.keyword() + "  →  " + String.format("%,d", a.target()) + "원 이하");
        };
        reload.run();
        JList<String> jlist = new JList<>(model);

        JTextField kw = new JTextField(14), price = new JTextField(9);
        JButton add = new JButton("추가");
        JPanel north = new JPanel(new FlowLayout(FlowLayout.LEFT));
        north.add(new JLabel("키워드:")); north.add(kw);
        north.add(new JLabel("목표가(원):")); north.add(price);
        north.add(add);

        add.addActionListener(e -> {
            try {
                String k = main_search.sanitize(kw.getText());
                int target = Integer.parseInt(price.getText().replace(",", "").trim());
                if (target <= 0) throw new NumberFormatException();
                List<Alert> list = load();
                list.removeIf(a -> a.keyword().equals(k));
                list.add(new Alert(k, target));
                save(list);
                reload.run();
                kw.setText(""); price.setText("");
            } catch (NumberFormatException ex) {
                JOptionPane.showMessageDialog(d, "목표가는 1 이상의 숫자로 입력하세요.", "입력 오류", JOptionPane.WARNING_MESSAGE);
            } catch (IllegalArgumentException ex) {
                JOptionPane.showMessageDialog(d, ex.getMessage(), "입력 오류", JOptionPane.WARNING_MESSAGE);
            }
        });

        JButton del = new JButton("삭제");
        JButton check = new JButton("지금 확인");
        JButton close = new JButton("닫기");
        del.addActionListener(e -> {
            int i = jlist.getSelectedIndex();
            if (i < 0) return;
            List<Alert> list = load();
            if (i < list.size()) { list.remove(i); save(list); reload.run(); }
        });
        check.addActionListener(e -> {
            check.setEnabled(false);
            new Thread(() -> {
                List<String> hits = findHits(false);
                SwingUtilities.invokeLater(() -> {
                    check.setEnabled(true);
                    JOptionPane.showMessageDialog(d,
                            hits.isEmpty() ? "목표가 이하 매물이 없습니다." : String.join("\n", hits),
                            "확인 결과", JOptionPane.INFORMATION_MESSAGE);
                });
            }).start();
        });
        close.addActionListener(e -> d.dispose());

        JPanel south = new JPanel(new FlowLayout(FlowLayout.RIGHT));
        south.add(del); south.add(check); south.add(close);
        JScrollPane sp = new JScrollPane(jlist);
        sp.setBorder(BorderFactory.createTitledBorder("등록된 알림 (프로그램 실행 중 10분마다 자동 확인)"));
        d.add(north, BorderLayout.NORTH);
        d.add(sp, BorderLayout.CENTER);
        d.add(south, BorderLayout.SOUTH);
        d.setSize(560, 380);
        d.setLocationRelativeTo(owner);
        d.setVisible(true);
    }
}
