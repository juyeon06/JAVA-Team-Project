package dgnjava;

import com.formdev.flatlaf.FlatClientProperties;
import com.formdev.flatlaf.FlatDarkLaf;
import com.formdev.flatlaf.FlatLaf;
import com.formdev.flatlaf.FlatLightLaf;
import dgnjava.MarketRepository.Defect;
import dgnjava.MarketRepository.Listing;
import javax.swing.*;
import javax.swing.border.EmptyBorder;
import javax.swing.table.AbstractTableModel;
import javax.swing.table.DefaultTableCellRenderer;
import javax.swing.table.TableCellRenderer;
import java.awt.*;
import java.awt.event.MouseAdapter;
import java.awt.event.MouseEvent;
import java.math.BigDecimal;
import java.math.RoundingMode;
import java.net.URI;
import java.nio.file.Path;
import java.text.NumberFormat;
import java.util.EnumMap;
import java.util.List;
import java.util.Locale;
import java.util.Objects;
import java.util.concurrent.ExecutionException;

/** 팀 프로젝트의 JFrame이나 JTabbedPane에도 바로 추가할 수 있는 검색 화면. */
public final class MarketPanel extends JPanel {
    private static final String APP_TITLE = "중고장터 하자 감가율 계산기";
    private static final String STATS_HEADING = "하자 없는 상품의 평균가격: %s  ·  하자 종류별 평균 감가율";
    private static final String SECONDARY_TEXT_STYLE =
            "[light]foreground: #54656d; [dark]foreground: #b7c5cb";

    private final JTextField query = new JTextField("아이폰 17 프로 256GB");
    private final JButton search = new JButton("검색");
    private final JButton open = new JButton("선택한 매물 열기");
    private final JLabel statsHeading = label(STATS_HEADING.formatted("—"), 14, true);
    private final JLabel resultTitle = label("매물", 17, true);
    private final JLabel reference = label("", 13, false);
    private final EnumMap<Defect, StatCard> stats = new EnumMap<>(Defect.class);
    private final ListingsModel model = new ListingsModel();
    private final JTable table = new JTable(model);
    private final CardLayout cards = new CardLayout();
    private final JPanel results = new JPanel(cards);
    private final JTextArea notice = new JTextArea();
    private List<Listing> all = List.of();

    public MarketPanel(Path database) {
        super(new BorderLayout(0, 18));
        putClientProperty(FlatClientProperties.STYLE,
                "[light]background: #f6f8f9; [dark]background: #24292d");
        setBorder(new EmptyBorder(20, 24, 20, 24));
        add(searchArea(), BorderLayout.NORTH);
        add(listArea(), BorderLayout.CENTER);
        search.addActionListener(e -> applySearch());
        query.addActionListener(e -> applySearch());
        open.addActionListener(e -> openSelected());
        load(database);
    }

    private JPanel searchArea() {
        JPanel form = panel(new BorderLayout(0, 9));
        JPanel heading = panel(new BorderLayout(12, 0));
        heading.add(label(APP_TITLE, 25, true), BorderLayout.CENTER);
        JButton theme = new JButton(nextThemeLabel());
        theme.putClientProperty(FlatClientProperties.BUTTON_TYPE, FlatClientProperties.BUTTON_TYPE_ROUND_RECT);
        theme.addPropertyChangeListener("UI", e -> theme.setText(nextThemeLabel()));
        theme.addActionListener(e -> {
            boolean installed = FlatLaf.isLafDark() ? FlatLightLaf.setup() : FlatDarkLaf.setup();
            if (installed) FlatLaf.updateUI();
        });
        heading.add(theme, BorderLayout.LINE_END);
        form.add(heading, BorderLayout.NORTH);
        JPanel bar = panel(new BorderLayout(8, 0));
        JLabel caption = label("검색어", 14, true);
        caption.setLabelFor(query);
        query.setFont(query.getFont().deriveFont(16f));
        query.setToolTipText("모델·용량이나 제목 키워드를 입력하세요. 빈 검색어는 전체 매물을 표시합니다.");
        search.setPreferredSize(new Dimension(84, 36));
        bar.add(caption, BorderLayout.WEST);
        bar.add(query, BorderLayout.CENTER);
        bar.add(search, BorderLayout.EAST);
        form.add(bar, BorderLayout.CENTER);

        JPanel metrics = panel(new BorderLayout(0, 7));
        statsHeading.setToolTipText("같은 모델·용량의 무하자 매물 평균가격을 천 원 단위로 반올림해 감가율과 감가액을 계산합니다.");
        metrics.add(statsHeading, BorderLayout.NORTH);
        JPanel strip = panel(new GridLayout(1, Defect.values().length, 10, 0));
        for (Defect defect : Defect.values()) {
            StatCard card = new StatCard(defect.label);
            stats.put(defect, card);
            strip.add(card);
        }
        metrics.add(strip, BorderLayout.CENTER);
        JPanel top = panel(new BorderLayout(0, 15));
        top.add(form, BorderLayout.NORTH);
        top.add(metrics, BorderLayout.CENTER);
        return top;
    }

    private JPanel listArea() {
        JPanel tools = panel(new BorderLayout(12, 0));
        tools.add(resultTitle, BorderLayout.WEST);
        tools.add(reference, BorderLayout.CENTER);
        open.setEnabled(false);
        tools.add(open, BorderLayout.EAST);

        table.setRowHeight(72);
        table.setFillsViewportHeight(true);
        table.setSelectionMode(ListSelectionModel.SINGLE_SELECTION);
        table.setShowVerticalLines(false);
        table.setShowHorizontalLines(true);
        table.putClientProperty(FlatClientProperties.STYLE,
                "[light]gridColor: #d6dee1; [dark]gridColor: #4b545b; "
                + "[light]selectionBackground: #f8e8de; [dark]selectionBackground: #644836; "
                + "[light]selectionForeground: #202f38; [dark]selectionForeground: #fff3ed");
        table.setFont(table.getFont().deriveFont(14f));
        table.getTableHeader().setReorderingAllowed(false);
        table.getTableHeader().setPreferredSize(new Dimension(0, 30));
        int[] widths = {78, 360, 112, 74, 84, 108, 78};
        for (int i = 0; i < widths.length; i++) {
            var column = table.getColumnModel().getColumn(i);
            column.setPreferredWidth(widths[i]);
            if (i != 1) column.setMaxWidth(widths[i] + 10);
        }
        table.getColumnModel().getColumn(1).setCellRenderer(new TitleCell());
        DefaultTableCellRenderer right = new DefaultTableCellRenderer();
        right.setHorizontalAlignment(SwingConstants.RIGHT);
        table.getColumnModel().getColumn(2).setCellRenderer(right);
        table.getColumnModel().getColumn(6).setCellRenderer(right);
        DefaultTableCellRenderer center = new DefaultTableCellRenderer();
        center.setHorizontalAlignment(SwingConstants.CENTER);
        for (int i = 3; i <= 5; i++) table.getColumnModel().getColumn(i).setCellRenderer(center);
        table.getSelectionModel().addListSelectionListener(e -> open.setEnabled(table.getSelectedRow() >= 0));
        table.addMouseListener(new MouseAdapter() {
            @Override public void mouseClicked(MouseEvent e) {
                if (SwingUtilities.isLeftMouseButton(e) && e.getClickCount() == 2 && table.rowAtPoint(e.getPoint()) >= 0) {
                    openSelected();
                }
            }
        });

        JScrollPane scroll = new JScrollPane(table);
        results.add(scroll, "table");
        notice.setEditable(false);
        notice.setFocusable(false);
        notice.setLineWrap(true);
        notice.setWrapStyleWord(true);
        notice.setFont(resultTitle.getFont().deriveFont(Font.PLAIN, 15f));
        notice.putClientProperty(FlatClientProperties.STYLE, SECONDARY_TEXT_STYLE);
        notice.setBorder(new EmptyBorder(22, 16, 16, 16));
        results.add(notice, "notice");

        JPanel body = panel(new BorderLayout(0, 9));
        body.add(tools, BorderLayout.NORTH);
        body.add(results, BorderLayout.CENTER);
        return body;
    }

    private void load(Path database) {
        query.setEnabled(false);
        search.setEnabled(false);
        showNotice("DB에서 매물과 대표 사진을 불러오는 중입니다.");
        // 사진 디코딩과 DB 조회를 화면 이벤트 스레드 밖에서 실행합니다.
        new SwingWorker<List<Listing>, Void>() {
            @Override protected List<Listing> doInBackground() throws Exception {
                return MarketRepository.load(database);
            }

            @Override protected void done() {
                try {
                    all = get();
                    query.setEnabled(true);
                    search.setEnabled(true);
                    applySearch();
                } catch (ExecutionException ex) {
                    showNotice("매물을 불러올 수 없습니다.\n" + ex.getCause().getMessage());
                } catch (InterruptedException ex) {
                    Thread.currentThread().interrupt();
                    showNotice("DB 읽기가 중단됐습니다.");
                }
            }
        }.execute();
    }

    private void applySearch() {
        String input = query.getText();
        MarketSearch.Query filter = MarketSearch.Query.parse(input);
        List<Listing> found = all.stream().filter(filter::matches).toList();
        table.clearSelection();
        model.setRows(found);
        updateStats(found, input.isBlank());
        resultTitle.setText("매물 " + found.size() + "개");
        reference.setText("");
        if (found.isEmpty()) {
            showNotice(all.isEmpty() ? "DB에 저장된 매물이 없습니다."
                    : "검색 결과가 없습니다. 검색어를 비우고 검색하면 전체 매물을 볼 수 있습니다.");
            return;
        }
        reference.setText("낮은 가격순");
        cards.show(results, "table");
        table.scrollRectToVisible(table.getCellRect(0, 0, true));
    }

    private void updateStats(List<Listing> found, boolean blankSearch) {
        if (blankSearch) {
            statsHeading.setText(STATS_HEADING.formatted("—"));
            stats.values().forEach(StatCard::showSearchPrompt);
            return;
        }

        var prices = found.stream().map(Listing::referencePrice).filter(Objects::nonNull)
                .distinct().sorted().toList();
        String price = "표본 없음";
        if (!prices.isEmpty()) {
            price = won(prices.get(0));
            if (prices.size() > 1) price += " ~ " + won(prices.get(prices.size() - 1)) + " (모델·용량별)";
        }
        statsHeading.setText(STATS_HEADING.formatted(price));
        for (Defect defect : Defect.values()) {
            stats.get(defect).update(MarketSearch.average(found, defect));
        }
    }

    private void showNotice(String text) {
        notice.setText(text);
        cards.show(results, "notice");
    }

    private void openSelected() {
        int row = table.getSelectedRow();
        if (row < 0) return;
        String address = model.row(table.convertRowIndexToModel(row)).url();
        try {
            URI url = URI.create(address);
            if (!"https".equalsIgnoreCase(url.getScheme()) || url.getHost() == null) {
                throw new IllegalArgumentException("올바른 HTTPS 주소가 아닙니다.");
            }
            Desktop.getDesktop().browse(url);
        } catch (java.io.IOException | IllegalArgumentException | UnsupportedOperationException | SecurityException ex) {
            JTextField copyable = new JTextField(address, 40);
            copyable.setEditable(false);
            JOptionPane.showMessageDialog(this, copyable, "브라우저에서 열 매물 주소", JOptionPane.INFORMATION_MESSAGE);
        }
    }

    private static class StatCard extends JPanel {
        private final JLabel value = label("—", 21, true);
        private final JLabel sample = label(" ", 12, false);

        StatCard(String name) {
            super(new BorderLayout(0, 1));
            putClientProperty(FlatClientProperties.STYLE,
                    "[light]background: #ffffff; [dark]background: #31383d; "
                    + "[light]border: 8,14,8,14,#d6dee1; [dark]border: 8,14,8,14,#4b545b");
            value.putClientProperty(FlatClientProperties.STYLE,
                    "[light]foreground: #a13e18; [dark]foreground: #ffb18c");
            sample.putClientProperty(FlatClientProperties.STYLE, SECONDARY_TEXT_STYLE);
            add(label(name, 14, true), BorderLayout.NORTH);
            add(value, BorderLayout.CENTER);
            add(sample, BorderLayout.SOUTH);
        }

        void showSearchPrompt() {
            value.setFont(value.getFont().deriveFont(13f));
            value.setText("<html>감가율을 보려면<br>검색어를 입력하세요</html>");
            sample.setText("");
        }

        void update(MarketSearch.Average data) {
            value.setFont(value.getFont().deriveFont(18f));
            if (data.present() == 0) {
                value.setText("표본 없음");
            } else {
                value.setText(data.percent() == null ? "미산정" : data.percent().toPlainString() + "%  ·  "
                        + won(data.amount()));
            }
            sample.setText("하자 있음 " + data.present() + "개  ·  산정 " + data.priced() + "개");
        }
    }

    private static class ListingsModel extends AbstractTableModel {
        private final String[] columns = {"대표 사진", "매물", "판매가", "액정 파손", "카메라 파손", "스크래치·찍힘", "감가율"};
        private List<Listing> rows = List.of();

        void setRows(List<Listing> items) { rows = items; fireTableDataChanged(); }
        Listing row(int index) { return rows.get(index); }
        @Override public int getRowCount() { return rows.size(); }
        @Override public int getColumnCount() { return columns.length; }
        @Override public String getColumnName(int i) { return columns[i]; }
        @Override public Class<?> getColumnClass(int i) { return i == 0 ? ImageIcon.class : String.class; }
        @Override public Object getValueAt(int r, int c) {
            Listing item = rows.get(r);
            return switch (c) {
                case 0 -> item.photo();
                case 1 -> item.title();
                case 2 -> won(item.price());
                case 3, 4, 5 -> statusText(item.status(Defect.values()[c - 3]));
                case 6 -> {
                    BigDecimal discount = item.discount();
                    yield discount == null ? "미산정"
                            : discount.setScale(2, RoundingMode.HALF_UP).stripTrailingZeros().toPlainString() + "%";
                }
                default -> throw new IndexOutOfBoundsException(c);
            };
        }
    }

    private class TitleCell extends JPanel implements TableCellRenderer {
        private final JLabel title = label("", 14, true);
        private final JLabel meta = label("", 12, false);
        TitleCell() {
            super(new GridLayout(2, 1));
            setBorder(new EmptyBorder(9, 6, 9, 4));
            title.putClientProperty("html.disable", Boolean.TRUE);
            title.setVerticalAlignment(SwingConstants.BOTTOM);
            meta.setVerticalAlignment(SwingConstants.TOP);
            add(title);
            add(meta);
        }
        @Override public Component getTableCellRendererComponent(JTable view, Object value, boolean selected,
                boolean focus, int row, int column) {
            Listing item = model.row(view.convertRowIndexToModel(row));
            setBackground(selected ? view.getSelectionBackground() : view.getBackground());
            Color text = selected ? view.getSelectionForeground() : view.getForeground();
            title.setForeground(text);
            meta.setForeground(text);
            title.setText(item.title());
            meta.setText("#" + item.id() + "  ·  " + item.model() + " " + item.storage() + "  ·  " + item.region());
            setToolTipText(item.title() + "  ·  무하자 평균가격 "
                    + (item.referencePrice() == null ? "표본 없음" : won(item.referencePrice())));
            return this;
        }
    }

    private static String statusText(String status) {
        if (status == null) return "미분석";
        return switch (status) {
            case "present" -> "있음";
            case "absent" -> "없음";
            case "not_applicable" -> "해당 없음";
            default -> "불명";
        };
    }

    private static JPanel panel(LayoutManager layout) {
        JPanel p = new JPanel(layout);
        p.setOpaque(false);
        return p;
    }

    private static JLabel label(String text, int size, boolean bold) {
        JLabel l = new JLabel(text);
        l.setFont(l.getFont().deriveFont(bold ? Font.BOLD : Font.PLAIN, (float) size));
        return l;
    }

    private static String won(Number n) { return NumberFormat.getIntegerInstance(Locale.KOREA).format(n) + "원"; }

    private static String nextThemeLabel() {
        return FlatLaf.isLafDark() ? "라이트 테마로 전환" : "다크 테마로 전환";
    }

    /** 첫 Swing 화면을 만들기 전에 앱의 테마를 설정합니다. */
    public static void installTheme() {
        FlatLightLaf.setup();
        UIManager.put("Button.arc", 12);
        UIManager.put("TextComponent.arc", 12);
    }

    public static void main(String[] args) {
        Path database = args.length == 0 ? Path.of("data", "products.db") : Path.of(args[0]);
        SwingUtilities.invokeLater(() -> {
            installTheme();
            JFrame frame = new JFrame(APP_TITLE);
            frame.setDefaultCloseOperation(WindowConstants.EXIT_ON_CLOSE);
            frame.setContentPane(new MarketPanel(database));
            frame.setSize(1060, 700);
            frame.setMinimumSize(new Dimension(790, 470));
            frame.setLocationRelativeTo(null);
            frame.setVisible(true);
        });
    }
}
