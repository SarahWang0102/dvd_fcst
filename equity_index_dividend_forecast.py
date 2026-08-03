"""
# 股指分红预测
"""
import datetime
import logging
from datetime import date
from typing import List, Union

import numpy as np
import pandas as pd
import rqdatac as rq
# from dvd_fcst.admin.admin import AdminAccess
from core.db_io.admin.admin_bear import AdminAccess

logger = logging.getLogger(__name__)


class ReportRqData:

    @staticmethod
    def get_index_weights(start_date, end_date, order_book_id):
        start_date_init = start_date - datetime.timedelta(days=40)
        if order_book_id.split('.')[1] == 'SH':
            order_book_id_ = f"{order_book_id.split('.')[0]}.XSHG"
        else:
            order_book_id_ = order_book_id
        # 获取T-1日的权重
        data_df = rq.index_weights_ex(
            order_book_id_, date=None, start_date=start_date_init.isoformat(), end_date=end_date.isoformat(),
            market='cn')
        if data_df is None or data_df.empty:
            return False
        data_df = data_df.reset_index()

        # rq的指数权重是当日收盘价计算当日权重，wind是将当日收盘价权重标记为下一交易日权重，为了与wind统一使用时不进行滞后处理，标记下一个交易日处理
        # 考虑到rq数据更新较晚，采用T-2日的权重数据
        trading_dates = rq.get_trading_dates(
            start_date_init, end_date + datetime.timedelta(days=40), market='cn'
        )
        dict_next_td = {}
        for i in np.arange(len(trading_dates) - 2):
            dict_next_td.update({pd.to_datetime(trading_dates[i]): pd.to_datetime(trading_dates[i + 2])})
        data_df['trade_dt'] = data_df['date'].apply(lambda x: dict_next_td[x])
        data_df['weight'] = data_df['weight'] * 100
        data_df['s_info_windcode'] = order_book_id
        data_df['dt_weight'] = data_df['date']
        data_df['s_con_windcode'] = data_df['order_book_id'].apply(lambda x:x.replace('XSHE','SZ').replace('XSHG','SH'))
        data_df = data_df[data_df['trade_dt'] >= pd.to_datetime(start_date)]
        return data_df


class ReportDbData:


    @staticmethod
    def get_AShareIncome(ref_date, report_period, stock_id):
        """
        # 获取特定日期之间发布的股票正式报告
        """
        ref_date_str = ref_date.strftime("%Y-%m-%d")

        if isinstance(report_period, list):
            report_period_str = ", ".join(f"'{d.isoformat()}'" for d in report_period)
            sql = (
                "select s_info_windcode,ann_dt,statement_type,report_period,net_profit_excl_min_int_inc as net_profit "
                f"from wind.AShareIncome where ann_dt <= '{ref_date_str}' "
                f"and statement_type='408001000' and s_info_windcode = '{stock_id}' "
                f"and report_period in ({report_period_str})")
        else:
            report_period_str = report_period.strftime("%Y-%m-%d")
            sql = ("select s_info_windcode,ann_dt,statement_type,report_period,net_profit_excl_min_int_inc as net_profit "
                   f"from wind.AShareIncome where ann_dt <= '{ref_date_str}' "
                   f"and statement_type='408001000' and s_info_windcode = '{stock_id}' "
                   f"and report_period='{report_period_str}'")

        df = pd.read_sql_query(sql, AdminAccess.engine_wind_clickhouse())
        return df


    @staticmethod
    def get_AShareIncome_hist_data(report_period, stock_id):
        """
        # 获取特定日期之间发布的股票正式报告
        """

        if isinstance(report_period, list):
            report_period_str = ", ".join(f"'{d.isoformat()}'" for d in report_period)
            sql = (
                "select s_info_windcode,ann_dt,statement_type,report_period,net_profit_excl_min_int_inc as net_profit "
                f"from wind.AShareIncome where "
                f"statement_type='408001000' and s_info_windcode = '{stock_id}' "
                f"and report_period in ({report_period_str})")
        else:
            report_period_str = report_period.strftime("%Y-%m-%d")
            sql = ("select s_info_windcode,ann_dt,statement_type,report_period,net_profit_excl_min_int_inc as net_profit "
                   f"from wind.AShareIncome where "
                   f"statement_type='408001000' and s_info_windcode = '{stock_id}' "
                   f"and report_period='{report_period_str}'")

        df = pd.read_sql_query(sql, AdminAccess.engine_wind_clickhouse())
        return df


    @staticmethod
    def get_AShareProfitNotice(ref_date, report_period, stock_id):
        """
        # 获取特定日期之间发布的股票业绩预告
        """
        ref_date_str = ref_date.strftime("%Y-%m-%d")
        report_period_str = report_period.strftime("%Y-%m-%d")
        sql = ("select s_info_windcode,s_profitnotice_date,s_profitnotice_period,"
               "0.5*10000*(s_profitnotice_netprofitmin+s_profitnotice_netprofitmax) as net_profit "
               f"from wind_fofstar.AShareProfitNotice "
               f"where s_profitnotice_date <= '{ref_date_str}' and s_profitnotice_period= '{report_period_str}' "
               f"and s_info_windcode = '{stock_id}'")

        df = pd.read_sql_query(sql, AdminAccess.engine_wind_fofstar())
        return df

    @staticmethod
    def get_AShareProfitExpress(ref_date, report_period, stock_id):
        """
        # 获取特定日期之间发布的股票业绩快报
        """
        ref_date_str = ref_date.strftime("%Y-%m-%d")
        report_period_str = report_period.strftime("%Y-%m-%d")
        sql = ("select s_info_windcode,ann_dt,report_period,net_profit_excl_min_int_inc as net_profit "
               f"from wind_fofstar.AShareProfitExpress "
               f"where ann_dt <= '{ref_date_str}' and report_period= '{report_period_str}' "
               f"and s_info_windcode = '{stock_id}'")

        df = pd.read_sql_query(sql, AdminAccess.engine_wind_fofstar())
        return df

    @staticmethod
    def get_AShareConsensusRollingData(ref_date, report_benchmark, stock_id):
        """
        # 获取对应基期的下一年度wind一致预期净利润
        """
        ref_date_str = ref_date.strftime("%Y-%m-%d")
        report_benchmark_str = report_benchmark.strftime("%Y%m%d")
        sql = ("select s_info_windcode, est_dt, rolling_type, net_profit, benchmark_yr "
               "from wind.AShareConsensusRollingData where est_dt = "
               "("
               "select max(est_dt) from wind.AShareConsensusRollingData "
               f"where est_dt <= '{ref_date_str}' and s_info_windcode = '{stock_id}' and rolling_type = 'FY1' "
               f"and benchmark_yr = '{report_benchmark_str}' "
               ") "
               f"and s_info_windcode = '{stock_id}' and rolling_type = 'FY1' and benchmark_yr = '{report_benchmark_str}'")

        df = pd.read_sql_query(sql, AdminAccess.engine_wind_clickhouse())
        return df

    @staticmethod
    def get_AShareDividend_target_dates(report_period_list, stock_id):
        """
        # 计算预案公告日（s_div_prelandate），股东大会公告日（s_div_smtgdate）与除权除息日（ex_dt）的时间间隔
        # 分红实施公告日（dvd_ann_dt）应已包含除权除息日（ex_dt）的信息
        """

        report_period_str = ", ".join(f"'{d.isoformat()}'" for d in report_period_list)

        sql = (
            "select s_info_windcode,report_period,s_div_prelandate,s_div_smtgdate,dvd_ann_dt,ex_dt from wind_fofstar.AShareDividend "
            f"where s_info_windcode = '{stock_id}' and report_period in ({report_period_str})")

        df = pd.read_sql_query(sql, AdminAccess.engine_wind_fofstar())
        return df


    @staticmethod
    def get_AShareDividend_dvd(report_period, stock_id):
        """
        # 获取每股分红数据
        """
        if isinstance(report_period, list):
            report_period_str = ", ".join(f"'{d.isoformat()}'" for d in report_period)
            sql = (
                "select s_info_windcode,report_period,s_div_prelandate,s_div_smtgdate,dvd_ann_dt,ex_dt,cash_dvd_per_sh_pre_tax as dividend "
                "from wind_fofstar.AShareDividend "
                f"where s_info_windcode = '{stock_id}' and report_period in ({report_period_str})")
        else:
            report_period_str = report_period.strftime("%Y-%m-%d")
            sql = (
                "select s_info_windcode,report_period,s_div_prelandate,s_div_smtgdate,dvd_ann_dt,ex_dt,cash_dvd_per_sh_pre_tax as dividend "
                "from wind_fofstar.AShareDividend "
                f"where s_info_windcode = '{stock_id}' and report_period = '{report_period_str}'")
        df = pd.read_sql_query(sql, AdminAccess.engine_wind_fofstar())
        return df

    @staticmethod
    def get_AShareCapitalization(report_period_list: List[Union[str, date]], stock_id: str) -> pd.DataFrame:
        if not report_period_list:
            raise ValueError("report_period_list 不能为空")

        # 清洗日期：统一转为 YYYYMMDD 格式（与数据库 change_dt 严格对齐），去重
        clean_dates = sorted(set(
            d.strftime('%Y-%m-%d') if isinstance(d, date) else d
            for d in report_period_list
        ), reverse=True)

        # 构建内存日期表
        date_subquery = " UNION ALL ".join(f"SELECT '{dt}' AS report_period" for dt in clean_dates)

        # 修复语法错误 & 逻辑隐患
        sql = f"""
                SELECT
                    t.report_period,
                    a.s_info_windcode,
                    a.change_dt,
                    a.tot_shr
                FROM (
                    {date_subquery}
                ) t
                LEFT JOIN wind_fofstar.AShareCapitalization a
                  ON a.s_info_windcode = '{stock_id}'
                 AND a.change_dt = (
                     SELECT MAX(change_dt)
                     FROM wind_fofstar.AShareCapitalization
                     WHERE s_info_windcode = '{stock_id}'
                       AND change_dt <= t.report_period
                 )
                ORDER BY t.report_period ASC;
            """
        df = pd.read_sql_query(sql, AdminAccess.engine_wind_fofstar())
        df['report_period'] = pd.to_datetime(df['report_period']).dt.date
        return df

    @staticmethod
    def get_AShareEODPrices(start_dt, end_dt, stock_id):
        start_dt_str = start_dt.strftime("%Y-%m-%d")
        end_dt_str = end_dt.strftime("%Y-%m-%d")

        # 判断 stock_id 类型并构建条件与参数
        if isinstance(stock_id, list):
            if not stock_id:  # 空列表直接返回空 DataFrame
                return pd.DataFrame()
            placeholders = ','.join(f"'{s}'" for s in stock_id)
            sql = (
                f"SELECT trade_dt, s_info_windcode, s_dq_close "
                f"FROM wind.AShareEODPrices "
                f"WHERE trade_dt >= '{start_dt_str}' AND trade_dt <= '{end_dt_str}' "
                f"AND s_info_windcode IN ({placeholders})"
            )
        else:
            sql = (
                f"SELECT trade_dt, s_info_windcode, s_dq_close "
                f"FROM wind.AShareEODPrices "
                f"WHERE trade_dt >= '{start_dt_str}' AND trade_dt <= '{end_dt_str}' "
                f"AND s_info_windcode = {stock_id}"
            )

        df = pd.read_sql_query(sql, AdminAccess.engine_wind_clickhouse())
        return df

    @staticmethod
    def get_AIndexEODPrices(start_dt, end_dt, s_info_windcode):
        start_dt_str = start_dt.strftime("%Y-%m-%d")
        end_dt_str = end_dt.strftime("%Y-%m-%d")
        sql = (
            f"select trade_dt,s_info_windcode,s_dq_close "
            f"from wind.AIndexEODPrices where trade_dt >= '{start_dt_str}' "
            f"and trade_dt <= '{end_dt_str}' "
            f"and s_info_windcode = '{s_info_windcode}' "
        )
        df = pd.read_sql_query(sql, AdminAccess.engine_wind_clickhouse())
        return df


    @staticmethod
    def get_CIndexFuturesEODPrices(s_info_windcode, start_dt, end_dt,query_field_list=None):
        if query_field_list is None:
            query_field_list = ['trade_dt','s_info_windcode','s_dq_close']
        query_field_list_str = ", ".join(q for q in query_field_list)
        start_dt_str = start_dt.strftime("%Y-%m-%d")
        end_dt_str = end_dt.strftime("%Y-%m-%d")

        # 判断 stock_id 类型并构建条件与参数
        if isinstance(s_info_windcode, list):
            if not s_info_windcode:  # 空列表直接返回空 DataFrame
                return pd.DataFrame()
            placeholders = ','.join(f"'{s}'" for s in s_info_windcode)
            sql = (
                f"select {query_field_list_str} "
                f"from wind.CIndexFuturesEODPrices where trade_dt >= '{start_dt_str}' "
                f"and trade_dt <= '{end_dt_str}' "
                f"and s_info_windcode in ({placeholders}) "
            )
        else:
            sql = (
                f"select {query_field_list_str} "
                f"from wind.CIndexFuturesEODPrices where trade_dt >= '{start_dt_str}' "
                f"and trade_dt <= '{end_dt_str}' "
                f"and s_info_windcode = '{s_info_windcode}' "
            )
        df = pd.read_sql_query(sql, AdminAccess.engine_wind_clickhouse())
        return df


    @staticmethod
    def get_CFuturesDescription(name_code,query_field_list=None):
        if query_field_list is None:
            query_field_list = ['s_info_windcode', 's_info_listdate', 's_info_delistdate']
        query_field_list_str = ", ".join(q for q in query_field_list)
        sql = (
            f"select {query_field_list_str} "
            f"from wind_fofstar.CFuturesDescription where fs_info_sccode = '{name_code}' "
        )
        df = pd.read_sql_query(sql, AdminAccess.engine_wind_fofstar())
        return df


class ReportUtil:

    @staticmethod
    def get_report_periods(ref_date: Union[str, datetime.date], count: int = 8) -> List[datetime.date]:
        """
        获取严格小于给定日期的最近 N 个季度末报告期日期（默认8个）
        报告期固定为自然日：03-31, 06-30, 09-30, 12-31
        返回列表按时间倒序排列（最近在前）

        :param ref_date: 参考日期（date 对象或 'YYYY-MM-DD' 字符串）
        :param count: 需要返回的报告期数量，默认为 8（覆盖近两年口径）
        :return: 严格小于 ref_date 的报告期 date 列表
        """
        if isinstance(ref_date, str):
            ref_date = datetime.date.fromisoformat(ref_date)
        elif not isinstance(ref_date, datetime.date):
            raise TypeError("ref_date 必须是 date 对象或 'YYYY-MM-DD' 格式的字符串")

        result = []
        # 固定季度末：12月、9月、6月、3月（按倒序遍历）
        quarter_ends = [(12, 31), (9, 30), (6, 30), (3, 31)]
        year = ref_date.year

        # 向前遍历年份，直到凑齐 count 个严格小于 ref_date 的日期
        while len(result) < count:
            for m, d in quarter_ends:
                candidate = datetime.date(year, m, d)
                if candidate < ref_date:
                    result.append(candidate)
                    if len(result) == count:
                        break
            year -= 1

        return result

    @staticmethod
    def get_report_net_income(ref_date: Union[str, datetime.date], report_period: Union[str, datetime.date], stock_id: str):
        """
        # 基于公司报表获取净利润数据
        """
        if isinstance(ref_date, str):
            ref_date = datetime.date.fromisoformat(ref_date)
        elif not isinstance(ref_date, datetime.date):
            raise TypeError("ref_date 必须是 date 对象或 'YYYY-MM-DD' 格式的字符串")
        if isinstance(report_period, str):
            report_period = datetime.date.fromisoformat(report_period)
        elif not isinstance(report_period, datetime.date):
            raise TypeError("report_date 必须是 date 对象或 'YYYY-MM-DD' 格式的字符串")

        # 正式报告
        df_np = ReportDbData.get_AShareIncome(ref_date, report_period, stock_id)
        if df_np is None or df_np.empty:
            # 获取业绩快报
            df_np = ReportDbData.get_AShareProfitExpress(ref_date, report_period, stock_id)
            if df_np is None or df_np.empty:
                # 获取业绩预告
                df_np = ReportDbData.get_AShareProfitNotice(ref_date, report_period, stock_id)
                if df_np is None or df_np.empty:
                    return
        net_profit = df_np['net_profit'].values[0]
        if df_np.shape[0] > 1:
            logger.info('业绩报告包含多条重复数据，请进行检查')
        logger.info(f'获取到股票{stock_id}，报告期{report_period},净利润: {net_profit}')

        return net_profit


    @staticmethod
    def get_net_income_hist_mean(report_period_list: List[Union[str, date]], stock_id: str):
        """
        # 查询历史净利润数据
        # 默认财务报表已出
        """
        if not report_period_list:
            raise ValueError("report_period_list 不能为空")

        # 正式报告
        df_np = ReportDbData.get_AShareIncome_hist_data(report_period_list, stock_id)
        if df_np is None or df_np.empty:
            return
        net_profit = df_np['net_profit'].mean()

        return net_profit


    @staticmethod
    def get_wind_consensus(ref_date: Union[str, datetime.date], report_period: Union[str, datetime.date], stock_id: str):
        """
        # 基于wind一致预期获取年度净利润数据
        # 只支持年报
        """
        if isinstance(ref_date, str):
            ref_date = datetime.date.fromisoformat(ref_date)
        elif not isinstance(ref_date, datetime.date):
            raise TypeError("ref_date 必须是 date 对象或 'YYYY-MM-DD' 格式的字符串")
        if isinstance(report_period, str):
            report_period = datetime.date.fromisoformat(report_period)
        elif not isinstance(report_period, datetime.date):
            raise TypeError("report_date 必须是 date 对象或 'YYYY-MM-DD' 格式的字符串")

        if report_period.month != 12 or report_period.day != 31:
            logger.info('    wind一致预期净利润数据只支持年报')
            return

        # 计算基期，基期为report_period的上一年
        report_benchmark_year = report_period.year - 1
        report_benchmark = datetime.date(report_benchmark_year, report_period.month, report_period.day)

        # 获取对应基期的下一年一致预期数据
        df_np = ReportDbData.get_AShareConsensusRollingData(ref_date, report_benchmark, stock_id)
        if df_np is None or df_np.empty:
            # todo: 若基期没有数据，获取历史三年的平均值?
            return

        net_profit = df_np['net_profit'].values[0]
        est_dt = df_np['est_dt'].values[0]
        benchmark_yr = df_np['benchmark_yr'].values[0]
        if ref_date != est_dt:
            logger.info(f'    wind一致预期最新预测日期与ref date不一致：ref_date为 {ref_date}，est_dt为 {est_dt}')
        logger.info(f'获取到股票{stock_id}, 基期{benchmark_yr} ,wind一致净利润预测: {net_profit}')
        return net_profit

    @staticmethod
    def get_net_income(ref_date: Union[str, datetime.date], report_period: Union[str, datetime.date], stock_id: str):
        """
        # 获取特定报告期净利润
        """
        # 报告期净利润
        net_income = ReportUtil.get_report_net_income(ref_date, report_period, stock_id)
        if net_income is None:
            # wind一致预期净利润
            net_income = ReportUtil.get_wind_consensus(ref_date, report_period, stock_id)
            if net_income is None:
                # 过去三年平均净利润
                report_period_list = [
                    datetime.date(report_period.year-1, report_period.month, report_period.day),
                    datetime.date(report_period.year-2, report_period.month, report_period.day),
                    datetime.date(report_period.year-3, report_period.month, report_period.day),
                ]
                net_income = ReportUtil.get_net_income_hist_mean(report_period_list, stock_id)

        return net_income

    @staticmethod
    def get_hist_avg_notice_interval(report_period: Union[str, date], stock_id: str):
        """
        # 获取历史平均分红公告至除权除息日的时间间隔
        """
        if isinstance(report_period, str):
            report_period = datetime.date.fromisoformat(report_period)
        elif not isinstance(report_period, datetime.date):
            raise TypeError("report_period 必须是 date 对象或 'YYYY-MM-DD' 格式的字符串")

        # 获取与当前报告期之前的12个报告期
        report_period_list = ReportUtil.get_report_periods(
            report_period - datetime.timedelta(days=1), 12)

        # 获取基础数据
        df = ReportDbData.get_AShareDividend_target_dates(report_period_list, stock_id)
        if df.empty:
            return {
                'prelan_interval':np.nan,
                'smtg_interval':np.nan,
            }

        # 确保日期列为 datetime 类型（向量化计算前提）
        # errors='coerce' 会自动将无法解析的值转为 NaT，等价于 NaN
        date_cols = ['ex_dt', 's_div_prelandate', 's_div_smtgdate']
        for col in date_cols:
            if col in df.columns:
                df[col] = pd.to_datetime(df[col], errors='coerce')

        # 向量化计算间隔天数（自动处理 NaT/NaN，无需显式 if 判断）
        df['prelan_interval'] = (df['ex_dt'] - df['s_div_prelandate']).dt.days
        df['smtg_interval'] = (df['ex_dt'] - df['s_div_smtgdate']).dt.days

        dict_ret = {
            'prelan_interval': df['prelan_interval'].mean(),
            'smtg_interval': df['smtg_interval'].mean(),
        }
        return dict_ret

    @staticmethod
    def get_hist_avg_dividend_ratio(report_period: Union[str, date], stock_id: str):
        """
        # 计算历史平均分红率
        # 一个与当前时间无关的，仅计算历史报告期的方法
        """
        if isinstance(report_period, str):
            report_period = datetime.date.fromisoformat(report_period)
        elif not isinstance(report_period, datetime.date):
            raise TypeError("report_period 必须是 date 对象或 'YYYY-MM-DD' 格式的字符串")

        # 获取与当前报告期月份一致的三年历史报告期
        report_period_list = [
            datetime.date(report_period.year-1, report_period.month, report_period.day),
            datetime.date(report_period.year-2, report_period.month, report_period.day),
            datetime.date(report_period.year-3, report_period.month, report_period.day),
        ]

        # 获取历史每股分红数据
        df_dvd = ReportDbData.get_AShareDividend_dvd(report_period_list,stock_id)

        if df_dvd is None:
            return {
                'dvd_rate':0.,
                'last_ex_dt':np.nan,
            }

        # 获取历史净利润数据
        df_np = ReportDbData.get_AShareIncome_hist_data(report_period_list, stock_id)

        # 获取总股本数据
        df_cpt = ReportDbData.get_AShareCapitalization(report_period_list, stock_id)

        # 计算历史各报告期分红率
        df_rate = pd.merge(df_np[['s_info_windcode','report_period','net_profit']],
                           df_dvd[['s_info_windcode','report_period','dividend','ex_dt']],
                           on=['s_info_windcode','report_period'],
                           how='left')
        df_rate = pd.merge(df_rate,df_cpt[['s_info_windcode','report_period','tot_shr']],
                           on=['s_info_windcode', 'report_period'],
                           how='left')
        df_rate['dividend'] = df_rate['dividend'].fillna(0.)
        # df_rate['dvd_rate'] = df_rate['dividend'] * df_rate['tot_shr'] / df_rate['net_profit'] * 10000
        # 将 0 替换为 NaN，除法会得到 NaN，np.where 会在条件为 False 时用 0 覆盖它
        safe_net_profit = df_rate['net_profit'].replace(0, np.nan)
        df_rate['dvd_rate'] = np.where(
            df_rate['net_profit'] > 0,
            df_rate['dividend'] * df_rate['tot_shr'] / safe_net_profit * 10000,
            0
        )

        # 计算历史平均分红
        df_rate = df_rate.dropna(subset=['ex_dt'])
        if df_rate.empty:
            return {
                'dvd_rate':0.,
                'last_ex_dt':np.nan,
            }
        df_rate['report_period_month'] = pd.to_datetime(df_rate['report_period']).dt.strftime('%m%d')
        df_rate = df_rate.sort_values(by='report_period',ascending=False)
        dict_ret = {
            'dvd_rate':df_rate.groupby(['report_period_month'])['dvd_rate'].mean().values[0],
            'last_ex_dt':df_rate['ex_dt'].max()
        }
        return dict_ret

    @staticmethod
    def get_hist_info(report_period: Union[str, date], stock_id: str):
        dict_ret = ReportUtil.get_hist_avg_notice_interval(report_period, stock_id)
        dict_ret_1 = ReportUtil.get_hist_avg_dividend_ratio(report_period, stock_id)
        dict_ret.update(dict_ret_1)
        dict_ret.update({'report_period':report_period,'stock_id':stock_id})
        return dict_ret

    @staticmethod
    def get_dividend_forecast(ref_date: Union[str, date], report_period: Union[str, date], stock_id: str):
        """
        # 获取对于指定日期，特定股票归属特定报告期的分红金额
        """
        if isinstance(report_period, str):
            ref_date = datetime.date.fromisoformat(ref_date)
        elif not isinstance(ref_date, datetime.date):
            raise TypeError("ref_date 必须是 date 对象或 'YYYY-MM-DD' 格式的字符串")

        if isinstance(report_period, str):
            report_period = datetime.date.fromisoformat(report_period)
        elif not isinstance(report_period, datetime.date):
            raise TypeError("report_period 必须是 date 对象或 'YYYY-MM-DD' 格式的字符串")

        # 获取分红数据
        df_dvd = ReportDbData.get_AShareDividend_dvd(report_period,stock_id)
        if df_dvd.empty:
            dvd_ann_dt = np.nan
            s_div_smtgdate = np.nan
            s_div_prelandate = np.nan
        else:
            dvd_ann_dt = df_dvd['dvd_ann_dt'].values[0]
            s_div_smtgdate = df_dvd['s_div_smtgdate'].values[0]
            s_div_prelandate = df_dvd['s_div_prelandate'].values[0]

        ex_dt = np.nan
        # 拆解分红公告进展步骤
        if not pd.isna(dvd_ann_dt) and dvd_ann_dt <= ref_date:
            # 已经发布分红公告
            ex_dt = df_dvd['ex_dt'].values[0]
            dividend = df_dvd['dividend'].values[0]
        elif (not pd.isna(s_div_smtgdate) and s_div_smtgdate <= ref_date) or (not pd.isna(s_div_prelandate) and s_div_prelandate <= ref_date):
            # 已经发布股东大会公告/预案公告
            dividend = df_dvd['dividend'].values[0]
            # 查询历史公告日至分红日的平均时间长度
            hist_interval = ReportUtil.get_hist_avg_notice_interval(
                report_period, stock_id)
            smtg_intv_ = hist_interval['smtg_interval']
            prelan_intv_ = hist_interval['prelan_interval']
            if not pd.isna(s_div_smtgdate) and not pd.isna(smtg_intv_):
                # 使用历史股东大会公告日至分红日的平均时间长度
                ex_dt = s_div_smtgdate + datetime.timedelta(days=smtg_intv_)
            elif not pd.isna(s_div_prelandate) and not pd.isna(prelan_intv_):
                # 使用历史预案公告日至分红日的平均时间长度
                ex_dt = s_div_prelandate + datetime.timedelta(days=prelan_intv_)

        if pd.isna(ex_dt):
            # 前序条件不满足（未发布任何公告等），未获得分红日信息
            # 则查询历史三年内同报告期最后一次分红日期
            dvd_ret = ReportUtil.get_hist_avg_dividend_ratio(
                report_period, stock_id)
            last_ex_dt = dvd_ret['last_ex_dt']
            if pd.isna(last_ex_dt):
                # 无历史分红信息，则认为不分红
                dividend = 0.
                ex_dt = np.nan
            elif ref_date.strftime('%m-%d') >= last_ex_dt.strftime('%m-%d'):
                # 若当前日期大于分红日期，则认为不分红
                dividend = 0.
                ex_dt = np.nan
            else:
                # 否则，基于历史分红比率作为分红预测，基于上一次分红日期作为分红日期
                dvd_rate = dvd_ret['dvd_rate']
                ex_dt = datetime.date(ref_date.year, last_ex_dt.month, last_ex_dt.day)
                # 获取净利润数据
                net_profit = ReportUtil.get_net_income(ref_date,report_period,stock_id)
                if net_profit is None:
                    dividend = 0.
                    ex_dt = np.nan
                else:
                    # 获取总股本数据
                    df_cpt = ReportDbData.get_AShareCapitalization([ref_date], stock_id)
                    tot_shr = df_cpt['tot_shr'].values[0]

                    # 基于分红比率计算现金分红
                    dividend = dvd_rate / (tot_shr * 10000) * net_profit

        return {'ex_dt': ex_dt, 'dividend': dividend}

    @staticmethod
    def get_dividend_histdata(report_period: Union[str, date], stock_id: str):
        """
        # 获取正式报告分红数据
        """

        if isinstance(report_period, str):
            report_period = datetime.date.fromisoformat(report_period)
        elif not isinstance(report_period, datetime.date):
            raise TypeError("report_period 必须是 date 对象或 'YYYY-MM-DD' 格式的字符串")

        # 获取分红数据
        df_dvd = ReportDbData.get_AShareDividend_dvd(report_period,stock_id)
        df_dvd = df_dvd.dropna(subset=['ex_dt'])

        if df_dvd.empty:
            # 无历史分红信息，则认为不分红
            dividend = 0.
            ex_dt = np.nan
        else:
            ex_dt = df_dvd['ex_dt'].values[0]
            dividend = df_dvd['dividend'].values[0]

        return {'ex_dt': ex_dt, 'dividend': dividend}


class IndexDividendForecast:

    def __init__(self, start_date: date, end_date: date, index_id: str):
        """
        # 指数&股指期货合约分红预测
        """
        self.start_date = start_date
        self.end_date = end_date
        self.index_id = index_id
        # 起止日之间的全部交易日数据
        self.trading_date_list = rq.get_trading_dates(self.start_date, self.end_date, market='cn')
        # 每个交易日对应的历史报告日
        self.report_period_dict = {}
        self.nbr_report_period = 8 # 回看历史两年
        for dt_ in self.trading_date_list:
            report_period_list_ = ReportUtil.get_report_periods(dt_, self.nbr_report_period)
            self.report_period_dict.update({dt_: report_period_list_})
        # 支持的指数列表
        self.dict_index_name_code = {
            '000905.SH':'IC',
            '000300.SH':'IF',
            '000016.SH':'IH',
            '000852.SH':'IM'
        }
        self.df_eif_contracts = None
        # 更新指数权重数据
        self.set_index_components()

    def get_list_stock_ids(self):
        return self.list_stock_ids

    def set_index_components(self):
        """
        # 获取指数权重数据
        """
        # 股指期货对应的四大指数基于中证权重计算
        if self.index_id in list(self.dict_index_name_code.keys()):
            # 中证权重数据t日数据是基于t-1日收盘价计算的，t-1日更新
            df_weight = ReportRqData.get_index_weights(self.start_date, self.end_date, self.index_id)
            df_weight['trade_dt'] = pd.to_datetime(df_weight['trade_dt']).dt.date
            df_weight['weight'] = df_weight['weight']/100.
            self.list_stock_ids = df_weight['s_con_windcode'].unique().tolist()
            self.df_weight = df_weight.rename(
                columns={'s_con_windcode': 'stock_id','trade_dt':'ref_date'})[['ref_date','s_info_windcode','stock_id','weight']]
            self.name_code = self.dict_index_name_code[self.index_id]
        else:
            raise ValueError(f'不支持指数 {self.index_id}')

    def set_metrics(self, ex_start_dt):
        logger.info('set metrics')
        # 获取指数成分股行情数据
        df_comp_metrics = ReportDbData.get_AShareEODPrices(
            ex_start_dt, self.end_date, self.list_stock_ids)
        # 获取指数行情数据
        df_index_metrics = ReportDbData.get_AIndexEODPrices(
            ex_start_dt, self.end_date, self.index_id
        )
        df_comp_metrics['trade_dt'] = pd.to_datetime(df_comp_metrics['trade_dt'])
        df_index_metrics['trade_dt'] = pd.to_datetime(df_index_metrics['trade_dt'])
        self.df_comp_metrics = df_comp_metrics.rename(columns={'s_info_windcode':'stock_id','s_dq_close':'stock_close'})
        self.df_index_metrics = df_index_metrics.rename(columns={'s_dq_close':'index_close'})

    def set_eif_contract_info(self):
        """
        # 对于每个交易日，获取index_id对应品种当前上市的股指期货合约列表
        """
        # 获取合约信息
        df_eif_info = ReportDbData.get_CFuturesDescription(
            name_code=self.name_code, query_field_list=['s_info_windcode','s_info_listdate','s_info_delistdate'])
        df_eif_info = df_eif_info[(~pd.isna(df_eif_info['s_info_listdate']))
                                  & (~pd.isna(df_eif_info['s_info_delistdate']))].copy()
        df_eif_info['s_info_listdate'] = pd.to_datetime(df_eif_info['s_info_listdate']).dt.date
        df_eif_info['s_info_delistdate'] = pd.to_datetime(df_eif_info['s_info_delistdate']).dt.date

        # 按交易日获取活跃合约
        ret = []
        for ref_date_ in self.trading_date_list:
            df_contracts_ = df_eif_info[(df_eif_info['s_info_listdate'] <= ref_date_)
                                        & (df_eif_info['s_info_delistdate'] >= ref_date_)]
            df_contracts_ = df_contracts_[['s_info_windcode','s_info_delistdate']].rename(columns={'s_info_delistdate':'maturity_dt'})
            df_contracts_['ref_date'] = ref_date_
            ret.append(df_contracts_)

        # 保存结果
        self.df_eif_contracts = pd.concat(ret)

    def set_future_contract_metrics(self):
        """
        # 获取期货合约行情数据
        """
        logger.info('set future contract metrics')
        if self.df_eif_contracts is None:
            self.set_eif_contract_info()
        list_future_contracts = self.df_eif_contracts['s_info_windcode'].unique().tolist()
        if len(list_future_contracts) == 0:
            self.df_future_metrics = None
            return
        df_future_metrics = ReportDbData.get_CIndexFuturesEODPrices(
            list_future_contracts, self.start_date, self.end_date,
            query_field_list=['trade_dt','s_info_windcode','s_dq_close'])
        df_future_metrics['trade_dt'] = pd.to_datetime(df_future_metrics['trade_dt'])
        self.df_future_metrics = df_future_metrics.rename(columns={'s_dq_close':'future_close'})

    def get_components_dividend_forecast_per_day(self, ref_date_):
        """
        # 针对特定交易日
        # 计算当日已知/可预测的分红点数与分红日期
        # 返回各成分股当前日期前12个报告期的分预期分红日期和分红金额
        """
        ret = []
        # 获取当前时间的成分股列表
        stock_id_list_ = self.df_weight[self.df_weight['ref_date'] == ref_date_]['stock_id'].tolist()
        # 查询当前日期前两年的历史报告期
        report_period_list = ReportUtil.get_report_periods(ref_date_, 12)
        for report_period_ in report_period_list:
            for stock_id_ in stock_id_list_:
                # 获取分红预测数据
                ret_dvd_ = ReportUtil.get_dividend_forecast(ref_date_, report_period_, stock_id_)
                ex_dt_ = ret_dvd_['ex_dt']
                if pd.isna(ex_dt_):
                    logger.info(f'stock {stock_id_} report period {report_period_} has no forecast dividend')
                    continue
                dividend_ = ret_dvd_['dividend']
                ret.append({
                    'ref_date': ref_date_,
                    'stock_id': stock_id_,
                    'ex_dt': ex_dt_,
                    'report_period': report_period_,
                    'dividend': dividend_,
                })
        df_ret = pd.DataFrame(ret)
        return df_ret

    def get_components_dividend_forecast(self):
        """
        # 计算当日已知/可预测的分红点数与分红日期
        # 返回各成分股当前日期前12个报告期的分预期分红日期和分红金额
        """
        # 构建结果container
        ret = []
        for ref_date_ in self.trading_date_list:
            # 获取当前时间的成分股列表
            stock_id_list_ = self.df_weight[self.df_weight['ref_date'] == ref_date_]['stock_id'].tolist()
            # 查询当前日期前两年的历史报告期
            report_period_list = ReportUtil.get_report_periods(ref_date_, 12)
            for report_period_ in report_period_list:
                for stock_id_ in stock_id_list_:
                    # 获取分红预测数据
                    ret_dvd_ = ReportUtil.get_dividend_forecast(ref_date_,report_period_,stock_id_)
                    ex_dt_ = ret_dvd_['ex_dt']
                    if pd.isna(ex_dt_):
                        logger.info(f'stock {stock_id_} report period {report_period_} has no forecast dividend')
                        continue
                    dividend_ = ret_dvd_['dividend']
                    ret.append({
                        'ref_date': ref_date_,
                        'stock_id': stock_id_,
                        'ex_dt': ex_dt_,
                        'report_period': report_period_,
                        'dividend': dividend_,
                    })
        df_ret = pd.DataFrame(ret)
        # df_ret.to_csv('components_dividend.csv', index=False)
        return df_ret

    def get_components_dividend_histdata(self):
        """
        # 获取成分股历史分红数据
        # 只查询正式报告
        # 用于预测数据验证
        """
        # 选择end_date之前的全部报告期（10年）
        report_period_list = ReportUtil.get_report_periods(self.end_date, 10*4)

        # 获取start_date至end_date之间指数对应的成分股列表
        stock_id_list_ = self.df_weight['stock_id'].unique().tolist()

        # 构建结果container
        ret = []

        for report_period_ in report_period_list:
            for stock_id_ in stock_id_list_:
                # 获取分红历史数据
                ret_dvd_ = ReportUtil.get_dividend_histdata(report_period_,stock_id_)
                ex_dt_ = ret_dvd_['ex_dt']
                if pd.isna(ex_dt_):
                    logger.info(f'stock {stock_id_} report period {report_period_} has no hist dividend')
                    continue
                dividend_ = ret_dvd_['dividend']
                ret.append({
                    'stock_id': stock_id_,
                    'ex_dt': ex_dt_,
                    'report_period': report_period_,
                    'dividend': dividend_,
                })
        df_ret = pd.DataFrame(ret)
        return df_ret

    def save_components_dividend_forecast(self):
        """
        # 按日保存分红预测结果
        """
        # 构建结果container
        for ref_date_ in self.trading_date_list:
            df_ret = self.get_components_dividend_forecast_per_day(ref_date_)
            df_ret.to_csv(f"cmpnt_dvd_fcst_{ref_date_.strftime('%Y%m%d')}.csv", index=False)

    def cal_index_dividend(self, df_components_dividend):
        """
        # 基于成分股分红数据计算指数分红预测
        """
        # 将成份股权重数据与分红预测数据合并
        df_com_dvd = pd.merge(df_components_dividend, self.df_weight, how='left', on=['ref_date','stock_id'])

        # 获取行情数据
        ex_start_dt = df_com_dvd['ex_dt'].min() - datetime.timedelta(days=60)
        self.set_metrics(ex_start_dt)

        # 查询分红日期对应的最新行情数据
        # 确保日期格式
        df_com_dvd['ex_dt'] = pd.to_datetime(df_com_dvd['ex_dt'])
        self.df_comp_metrics['trade_dt'] = pd.to_datetime(self.df_comp_metrics['trade_dt'])
        self.df_index_metrics['trade_dt'] = pd.to_datetime(self.df_index_metrics['trade_dt'])

        # 确保“时间列”已排序（merge_asof 要求）
        df_comp_metrics_sorted = self.df_comp_metrics.sort_values('trade_dt')
        df_index_metrics_sorted = self.df_index_metrics.sort_values('trade_dt')
        df_com_dvd_sorted = df_com_dvd.sort_values('ex_dt')

        # 执行 as-of merge
        merged_df = pd.merge_asof(
            df_com_dvd_sorted,  # 左表
            df_comp_metrics_sorted,  # 右表
            left_on='ex_dt',  # 左表匹配列
            right_on='trade_dt',  # 右表匹配列
            by='stock_id',  # 分组列（先精确匹配 stock_id）
            direction='backward',  # 找 < ex_dt 的最大 trade_dt
            allow_exact_matches = False  # 不包含等于

        )
        merged_df = merged_df.drop('trade_dt', axis=1)
        merged_df = pd.merge_asof(
            merged_df,  # 左表
            df_index_metrics_sorted,  # 右表
            left_on='ex_dt',  # 左表匹配列
            right_on='trade_dt',  # 右表匹配列
            by='s_info_windcode',  # 分组列（先精确匹配 stock_id）
            direction='backward',  # 找 < ex_dt 的最大 trade_dt
            allow_exact_matches = False  # 不包含等于

        )

        # 计算分红
        def cal_index_dvd(x):
            dvd_i = x['dividend'] / x['stock_close'] * x['weight'] * x['index_close']
            return dvd_i

        merged_df['dvd'] = merged_df.apply(cal_index_dvd, axis=1)
        df_index_dvd = merged_df.groupby(by=['ref_date','ex_dt','s_info_windcode'])['dvd'].sum()
        df_index_dvd = df_index_dvd.reset_index()
        df_index_dvd['ex_dt'] = pd.to_datetime(df_index_dvd['ex_dt']).dt.date

        return df_index_dvd

    def cal_eif_dvd_adj(self, df_components_dividend):
        """
        # 获取股指期货各合约分红调整点数
        """
        # 获取股指期货合约与行情数据
        self.set_eif_contract_info()
        self.set_future_contract_metrics()
        if self.df_future_metrics is None:
            return

        # 获取指数成分股加权分红
        df_index_dvd = self.cal_index_dividend(df_components_dividend)
        # 只选取ref date之后的分红
        df_index_dvd = df_index_dvd[df_index_dvd['ex_dt'] > df_index_dvd['ref_date']]

        # 计算股指期货到期日前的累积预测分红点数
        ret = []
        for i in np.arange(len(self.df_eif_contracts)):
            row = self.df_eif_contracts.iloc[i].copy()
            ref_date_ = row['ref_date']
            maturity_date_ = row['maturity_dt']
            df_dvd_ = df_index_dvd[(df_index_dvd['ref_date'] == ref_date_) & (df_index_dvd['ex_dt'] <= maturity_date_)]
            dvd_ = df_dvd_['dvd'].sum()
            row['dvd_forecast'] = dvd_
            ret.append(row.to_frame().transpose())
        df_ret = pd.concat(ret,ignore_index=True)
        df_ret = df_ret.rename(columns={'ref_date':'trade_dt'})
        df_ret['trade_dt'] = pd.to_datetime(df_ret['trade_dt'])
        df_ret['maturity_dt'] = pd.to_datetime(df_ret['maturity_dt'])

        # 计算分红调整的基差
        df_basis = pd.merge(df_ret,self.df_future_metrics,on=['trade_dt','s_info_windcode'],how='left')
        df_basis = pd.merge(df_basis,self.df_index_metrics[['trade_dt','index_close']],on=['trade_dt'],how='left')
        df_basis['basis'] = df_basis['future_close'] - df_basis['index_close']
        df_basis['basis_dvd_adj'] = df_basis['future_close'] - df_basis['index_close'] + df_basis['dvd_forecast']

        # 计算基差率（单位为%）
        df_basis['basis_pct'] = (df_basis['future_close'] - df_basis['index_close']) / \
                                      df_basis['future_close'] * 100
        df_basis['basis_pct_dvd_adj'] = (df_basis['future_close'] - df_basis['index_close'] + df_basis['dvd_forecast']) / \
                                df_basis['future_close'] * 100

        # 计算年化基差率
        df_basis['ttm'] = (df_basis['maturity_dt'] - df_basis['trade_dt']).dt.days
        mask = df_basis['ttm'] > 0
        df_basis['basis_pct_annual'] = np.nan  # 先初始化为 NaN
        df_basis['basis_pct_annual_dvd_adj'] = np.nan  # 先初始化为 NaN
        df_basis.loc[mask, 'basis_pct_annual_dvd_adj'] = (
                df_basis.loc[mask, 'basis_pct_dvd_adj'] / df_basis.loc[mask, 'ttm'] * 365
        )
        df_basis.loc[mask, 'basis_pct_annual'] = (
                df_basis.loc[mask, 'basis_pct'] / df_basis.loc[mask, 'ttm'] * 365
        )

        # 调整输出格式
        df_basis = df_basis[['trade_dt','s_info_windcode','dvd_forecast','basis','basis_dvd_adj','basis_pct','basis_pct_dvd_adj','basis_pct_annual','basis_pct_annual_dvd_adj']]
        df_basis_ret = df_basis.set_index(['trade_dt','s_info_windcode']).stack().reset_index().rename(columns={'level_2':'label',0:'value'})
        return df_basis_ret


def logging_config(level=None):
    if level is None:
        level = logging.INFO
    logging.basicConfig(
        level=level,
        format='%(asctime)s %(name)s %(levelname)-8s %(message)s'
    )

if __name__ == '__main__':
    rq.init()
    logging_config()

    index_id = '000905.SH'
    start_date = datetime.date(2026, 4, 27)
    end_date = datetime.date(2026, 5, 28)
    idf = IndexDividendForecast(start_date, end_date, index_id)
    # idf.set_future_contract_metrics()
    # idf.set_metrics(start_date)
    res = idf.save_components_dividend_forecast()
    print('')
