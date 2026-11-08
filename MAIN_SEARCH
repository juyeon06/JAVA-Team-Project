package JAVATEAM;
import javax.swing.*;
import javax.swing.table.DefaultTableCellRenderer;
import javax.swing.table.DefaultTableModel;
import java.awt.*;
import java.awt.event.MouseAdapter;
import java.awt.event.MouseEvent;
import java.awt.event.WindowAdapter;
import java.awt.event.WindowEvent;
import java.net.URI;
import java.util.ArrayList;
import java.util.Comparator;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;

/**
 * MAIN_SEARCH- 상품 검색
 * 상품명 키워드를 입력하면 (공백/특수문자 정리 후) 당근마켓·번개장터에서 실제로 검색해서
 * 플랫폼별 가격 비교표와 전체 매물 목록(출처 플랫폼 표시)을 보여줌
 * 검색 대상 플랫폼은 MAIN_FILTER 가 저장한 선택값을 쓴다.
 */
public class main_search extends JFrame {
    private final JTextField field = new JTextField(26);
    private final JLabel platformLabel = new JLabel();
    private final JLabel status = new JLabel("검색어를 입력하세요.");

    private final DefaultTableModel compareModel = new DefaultTableModel(
            new String[]{"플랫폼", "검색 결과", "평균가", "최저가", "최고가"}, 0) {
        @Override public boolean isCellEditable(int r, int c) { return false; }
    };
    private final DefaultTableModel itemModel = new DefaultTableModel(
            new String[]{"플랫폼(출처)", "상품명", "가격(원)", "등록일"}, 0) {
        @Override public boolean isCellEditable(int r, int c) { return false; }
        @Override public Class<?> getColumnClass(int c) { return c == 2 ? Integer.class : String.class; }
    };
    private final JTable itemTable = new JTable(itemModel);
    private final List<product> shown = new ArrayList<>();

    private static class Fetch {
        final List<String> order = new ArrayList<>();
        final Map<String, List<product>> data = new LinkedHashMap<>();
        final Map<String, String> errors = new LinkedHashMap<>();
    }

    public main_search() {
        super("중고장터 시세확인 - 상품 검색");
        setDefaultCloseOperation(DISPOSE_ON_CLOSE);
        setSize(900, 650);
        setLocationRelativeTo(null);
        setLayout(new BorderLayout(8, 8));

        // ----- 상단: 검색창 + (다른 기능 창 열기) -----
        JButton searchBtn = new JButton("검색");
        JPanel row1 = new JPanel(new FlowLayout(FlowLayout.LEFT));
        row1.add(new JLabel("상품명:"));
        row1.add(field);
        row1.add(searchBtn);

        JButton filterBtn = new JButton("플랫폼 선택");
        JButton recentBtn = new JButton("최근 검색어");
        JButton trendBtn = new JButton("인기 검색어");
        filterBtn.addActionListener(e -> new main_recent().setVisible(true));
        recentBtn.addActionListener(e -> new main_recent().setVisible(true));
        trendBtn.addActionListener(e -> new main_trend().setVisible(true));
        JPanel row2 = new JPanel(new FlowLayout(FlowLayout.LEFT));
        row2.add(filterBtn);
        row2.add(recentBtn);
        row2.add(trendBtn);
        row2.add(platformLabel);

        JPanel top = new JPanel();
        top.setLayout(new BoxLayout(top, BoxLayout.Y_AXIS));
        top.setBorder(BorderFactory.createEmptyBorder(8, 8, 0, 8));
        top.add(row1);
        top.add(row2);
        add(top, BorderLayout.NORTH);

        // ----- 중앙: 플랫폼별 가격 비교표 + 전체 매물 목록 -----
        JTable compareTable = new JTable(compareModel);
        compareTable.setRowHeight(24);
        compareTable.getColumnModel().getColumn(0).setCellRenderer(platformRenderer());
        JScrollPane compareScroll = new JScrollPane(compareTable);
        compareScroll.setBorder(BorderFactory.createTitledBorder("플랫폼별 가격 비교"));
        compareScroll.setPreferredSize(new Dimension(0, 120));

        itemTable.getColumnModel().getColumn(0).setCellRenderer(platformRenderer());
        itemTable.getColumnModel().getColumn(2).setCellRenderer(new DefaultTableCellRenderer() {
            { setHorizontalAlignment(RIGHT); }
            @Override protected void setValue(Object v) {
                setText(v instanceof Integer n ? String.format("%,d", n) : String.valueOf(v));
            }
        });
        itemTable.getColumnModel().getColumn(1).setPreferredWidth(420);
        itemTable.addMouseListener(new MouseAdapter() {
            @Override public void mouseClicked(MouseEvent e) {
                int row = itemTable.getSelectedRow();
                if (e.getClickCount() == 2 && row >= 0 && row < shown.size() && !shown.get(row).url().isEmpty()) {
                    try { Desktop.getDesktop().browse(URI.create(shown.get(row).url())); }
                    catch (Exception ex) { status.setText("링크를 열 수 없습니다."); }
                }
            }
        });
        JScrollPane itemScroll = new JScrollPane(itemTable);
        itemScroll.setBorder(BorderFactory.createTitledBorder("검색된 매물 (가격 낮은 순 / 더블클릭하면 해당 상품 페이지 열기)"));

        JPanel center = new JPanel(new BorderLayout(0, 6));
        center.setBorder(BorderFactory.createEmptyBorder(0, 8, 0, 8));
        center.add(compareScroll, BorderLayout.NORTH);
        center.add(itemScroll, BorderLayout.CENTER);
        add(center, BorderLayout.CENTER);

        status.setBorder(BorderFactory.createEmptyBorder(0, 10, 8, 10));
        add(status, BorderLayout.SOUTH);

        // ----- 이벤트 -----
        searchBtn.addActionListener(e -> doSearch(field.getText()));
        field.addActionListener(e -> doSearch(field.getText()));
        // MAIN_FILTER 에서 선택을 바꾸고 돌아오면 표시 갱신
        addWindowListener(new WindowAdapter() {
            @Override public void windowActivated(WindowEvent e) { showPlatforms(); }
        });
        showPlatforms();
    }

    /** 최근/인기 검색어 창에서 키워드를 눌렀을 때: 새 검색 창을 열고 바로 검색 */
    public static void open(String keyword) {
        main_search w = new main_search();
        w.setVisible(true);
        w.field.setText(keyword);
        w.doSearch(keyword);
    }

    private void showPlatforms() {
        platformLabel.setText("  검색 대상: " + String.join(", ", main_filter.loadSelected()));
    }

    /** 키워드 정리: 특수문자 → 공백, 연속 공백 1칸, 앞뒤 공백 제거. 비어 있으면 IllegalArgumentException */
    public static String sanitize(String raw) {
        if (raw == null) throw new IllegalArgumentException("검색어를 입력하세요.");
        String k = raw.replaceAll("[^\\p{L}\\p{N}\\s]", " ")
                      .replaceAll("\\s+", " ")
                      .trim();
        if (k.isEmpty())
            throw new IllegalArgumentException("검색어를 입력하세요. (공백/특수문자만으로는 검색할 수 없습니다)");
        return k.length() > 50 ? k.substring(0, 50) : k;
    }

    private void doSearch(String raw) {
        final String kw;
        try {
            kw = sanitize(raw);
        } catch (IllegalArgumentException ex) {
            JOptionPane.showMessageDialog(this, ex.getMessage(), "입력 오류", JOptionPane.WARNING_MESSAGE);
            return;
        }
        field.setText(kw);
        final List<String> platforms = main_filter.loadSelected();
        showPlatforms();
        main_recent.record(kw);
        main_trend.record(kw);
        status.setText("'" + kw + "' 검색 중... (" + String.join(", ", platforms) + " / 몇 초 걸릴 수 있습니다)");

        new SwingWorker<Fetch, Void>() {
            @Override protected Fetch doInBackground() {
                Fetch f = new Fetch();
                f.order.addAll(platforms);
                for (String p : platforms) {
                    try {
                        List<product> l = p.equals(main_filter.BUNJANG)
                                ? BunjangClient.search(kw) : Daangnclient.search(kw);
                        f.data.put(p, l);
                    } catch (Exception e) {
                        f.errors.put(p, e.getMessage() == null ? e.toString() : e.getMessage());
                    }
                }
                return f;
            }
            @Override protected void done() {
                try { render(kw, get()); }
                catch (Exception e) { status.setText("검색 중 오류: " + e.getMessage()); }
            }
        }.execute();
    }

    private void render(String kw, Fetch f) {
        compareModel.setRowCount(0);
        itemModel.setRowCount(0);
        shown.clear();

        List<product> all = new ArrayList<>();
        Map<String, resultcalc> stats = new LinkedHashMap<>();

        for (String pf : f.order) {
            if (f.errors.containsKey(pf)) {
                compareModel.addRow(new Object[]{pf, "조회 실패: " + f.errors.get(pf), "-", "-", "-"});
                continue;
            }
            List<product> list = f.data.get(pf);
            if (list == null || list.isEmpty()) {
                compareModel.addRow(new Object[]{pf, "검색 결과 없음", "-", "-", "-"});
                continue;
            }
            resultcalc s = resultcalc.calc(list);
            stats.put(pf, s);
            compareModel.addRow(new Object[]{pf, list.size() + "건 (분석 " + s.used() + "건)",
                    fmt(s.avg()) + "원", fmt(s.min()) + "원", fmt(s.max()) + "원"});
            all.addAll(list);
        }

        all.sort(Comparator.comparingInt(product::price));
        for (product p : all) {
            shown.add(p);
            itemModel.addRow(new Object[]{p.platform(), p.name(), p.price(), p.dateText()});
        }

        StringBuilder msg = new StringBuilder();
        if (stats.isEmpty()) {
            msg.append("'").append(kw).append("' 검색 결과가 없습니다.");
        } else {
            msg.append("'").append(kw).append("' 총 ").append(all.size()).append("건. ");
            if (stats.size() >= 2) {
                List<Map.Entry<String, resultcalc>> sorted = new ArrayList<>(stats.entrySet());
                sorted.sort(Comparator.comparingInt(e -> e.getValue().avg()));
                var cheap = sorted.get(0);
                var expensive = sorted.get(sorted.size() - 1);
                msg.append("평균가 기준 ").append(cheap.getKey()).append("이(가) ")
                   .append(expensive.getKey()).append("보다 ")
                   .append(fmt(expensive.getValue().avg() - cheap.getValue().avg())).append("원 저렴합니다. ");
            } else {
                msg.append("한 플랫폼의 결과만 있어 비교할 수 없습니다. ");
            }
            msg.append("(판매 희망가 기준, 평균/최저/최고는 아웃라이어 제외)");
        }
        status.setText(msg.toString());
    }

    private static String fmt(int n) { return String.format("%,d", n); }

    /** 플랫폼 이름을 색으로 구분: 당근마켓=주황, 번개장터=파랑 */
    private static DefaultTableCellRenderer platformRenderer() {
        return new DefaultTableCellRenderer() {
            @Override public Component getTableCellRendererComponent(JTable t, Object v, boolean sel,
                                                                     boolean foc, int r, int c) {
                Component comp = super.getTableCellRendererComponent(t, v, sel, foc, r, c);
                if (!sel) {
                    comp.setForeground(main_filter.DAANGN.equals(v) ? new Color(220, 110, 20)
                            : main_filter.BUNJANG.equals(v) ? new Color(30, 100, 220) : Color.BLACK);
                }
                return comp;
            }
        };
    }

    public static void main(String[] args) {
        SwingUtilities.invokeLater(() -> new main_search().setVisible(true));
    }
}
